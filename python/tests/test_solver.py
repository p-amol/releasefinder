import json
import math
import random
from pathlib import Path

import numpy as np
import pytest

from releasefinder import solver
from releasefinder.geodesy import LocalFrame, geodetic_to_ecef
from releasefinder.solver import Fix, geometry_warnings, locate, ranges_needed

TESTDATA = Path(__file__).resolve().parents[2] / "testdata"


def survey(lat, lon, depth_m, radius_m, n=6, noise_m=0.0, seed=0, bearings_deg=None):
    """
    Ship positions on a circle around a known release, with exact slant ranges.

    Ships are spread evenly round the circle, or placed at ``bearings_deg``
    (clockwise from north, as seen from the release) if given. Ranges are
    straight-line ECEF distances, computed independently of the solver's
    local frame, plus Gaussian noise of ``noise_m``. Returns (lats, lons,
    ranges).
    """
    rng = random.Random(seed)
    release = geodetic_to_ecef(lat, lon, -depth_m)
    m_per_deg_lat = 111_000.0
    m_per_deg_lon = 111_000.0 * math.cos(math.radians(lat))
    if bearings_deg is None:
        bearings_deg = [90 - math.degrees(2 * math.pi * k / n + 0.3) for k in range(n)]
    lats, lons, ranges = [], [], []
    for bearing in bearings_deg:
        b = math.radians(bearing)
        ship_lat = lat + radius_m * math.cos(b) / m_per_deg_lat
        ship_lon = lon + radius_m * math.sin(b) / m_per_deg_lon
        ship_lon = (ship_lon + 180) % 360 - 180
        ship = geodetic_to_ecef(ship_lat, ship_lon, 0.0)
        lats.append(ship_lat)
        lons.append(ship_lon)
        ranges.append(math.dist(ship, release) + rng.gauss(0, noise_m))
    return lats, lons, ranges


def miss_m(fix, lat, lon):
    """Horizontal distance between a fix and a true position, in metres."""
    dn = (fix.lat - lat) * 111_000.0
    de = ((fix.lon - lon + 180) % 360 - 180) * 111_000.0 * math.cos(math.radians(lat))
    return math.hypot(de, dn)


@pytest.mark.parametrize(
    ("lat", "lon"),
    [(0.0, 77.36), (45.0, -30.0), (72.0, 10.0), (-60.0, 179.99)],
    ids=["equator", "mid-latitude", "arctic", "southern-antimeridian"],
)
def test_recovers_exact_position(lat, lon):
    lats, lons, ranges = survey(lat, lon, depth_m=4000, radius_m=6000)
    fix = locate(lats, lons, ranges, depth_m=4000)
    assert fix.converged
    assert miss_m(fix, lat, lon) < 0.01
    assert fix.depth_m == pytest.approx(4000, abs=0.01)
    assert fix.rms_m < 0.001


def test_noisy_ranges_good_geometry():
    lats, lons, ranges = survey(
        10.0, 70.0, depth_m=4700, radius_m=7000, n=8, noise_m=5.0, seed=3
    )
    fix = locate(lats, lons, ranges, depth_m=4700)
    assert miss_m(fix, 10.0, 70.0) < 10
    assert 2 < fix.rms_m < 10  # misfit reflects the 5 m noise


def test_ship_directly_overhead():
    """A range shorter than the depth (noise, ship overhead) is still usable."""
    lats, lons, ranges = survey(10.0, 70.0, depth_m=4700, radius_m=7000, n=5)
    lats.append(10.0)
    lons.append(70.0)
    ranges.append(4700 - 3.0)  # overhead, and 3 m short
    fix = locate(lats, lons, ranges, depth_m=4700)
    assert fix.converged
    assert miss_m(fix, 10.0, 70.0) < 5


def test_too_few_ranges():
    with pytest.raises(ValueError, match="at least 3"):
        locate([0.0, 0.01], [0.0, 0.01], [5000.0, 5000.0], depth_m=4000)


def test_mismatched_lengths():
    with pytest.raises(ValueError, match="same length"):
        locate([0.0, 0.01, 0.02], [0.0, 0.01], [5000.0] * 3, depth_m=4000)


def test_example_survey_close_to_prototype():
    """The real survey: the new solver agrees with the prototype to within ~10 m."""
    case = json.loads((TESTDATA / "example_equator.json").read_text())
    st = case["stations"]
    fix = locate(
        [s["lat"] for s in st],
        [s["lon"] for s in st],
        [s["slant_range_km"] * 1000 for s in st],
        depth_m=case["depth_km"] * 1000,
    )
    exp = case["expected"]
    assert miss_m(fix, exp["lat"], exp["lon"]) < 15


# --- Error ellipse -----------------------------------------------------------


def fix_with_covariance(cov):
    """A Fix with a chosen covariance, to test the ellipse arithmetic alone."""
    return Fix(
        lat=0.0,
        lon=0.0,
        depth_m=0.0,
        residuals_m=np.zeros(3),
        iterations=1,
        converged=True,
        covariance=np.array(cov, dtype=float),
        station_bearings_deg=(0.0, 120.0, 240.0),
    )


ONE_SIGMA = 1 - math.exp(-0.5)  # the confidence at which k = 1


def test_ellipse_axes_along_east_and_north():
    e = fix_with_covariance([[4, 0], [0, 1]]).error_ellipse(1.0, ONE_SIGMA)
    assert e.semi_major_m == pytest.approx(2.0)
    assert e.semi_minor_m == pytest.approx(1.0)
    assert e.azimuth_deg == pytest.approx(90.0)  # long axis east-west


def test_ellipse_rotated_to_north_east():
    # Variance 4 along (1, 1)/sqrt(2) and 1 along (1, -1)/sqrt(2).
    e = fix_with_covariance([[2.5, 1.5], [1.5, 2.5]]).error_ellipse(1.0, ONE_SIGMA)
    assert e.semi_major_m == pytest.approx(2.0)
    assert e.semi_minor_m == pytest.approx(1.0)
    assert e.azimuth_deg == pytest.approx(45.0)


def test_ellipse_scales_with_sigma_and_confidence():
    fix = fix_with_covariance([[4, 0], [0, 1]])
    assert fix.error_ellipse(3.0, ONE_SIGMA).semi_major_m == pytest.approx(6.0)
    assert fix.error_ellipse(1.0, 0.95).semi_major_m == pytest.approx(2 * 2.4477, 1e-4)
    with pytest.raises(ValueError, match="confidence"):
        fix.error_ellipse(1.0, 1.0)


def test_ellipse_unconstrained_direction():
    e = fix_with_covariance([[math.inf] * 2] * 2).error_ellipse(5.0)
    assert e.semi_major_m == math.inf


def test_ellipse_round_when_ships_surround_release():
    lats, lons, ranges = survey(30.0, 20.0, depth_m=4000, radius_m=6000, n=8)
    e = locate(lats, lons, ranges, depth_m=4000).error_ellipse(5.0)
    assert e.semi_minor_m == pytest.approx(e.semi_major_m, rel=0.01)


def test_ellipse_long_north_south_when_ships_all_east():
    """Ships to the east pin down east-west well, north-south poorly."""
    lats, lons, ranges = survey(
        30.0, 20.0, depth_m=4000, radius_m=6000, bearings_deg=[60, 90, 120]
    )
    e = locate(lats, lons, ranges, depth_m=4000).error_ellipse(5.0)
    assert e.semi_major_m > 2 * e.semi_minor_m  # 2.2 here; 1.0 when surrounded
    assert min(e.azimuth_deg, 180 - e.azimuth_deg) < 5  # close to north-south


@pytest.mark.parametrize(
    "bearings_deg",
    [None, [60, 90, 120], [0, 100, 200, 300]],
    ids=["surrounded", "all-east", "four"],
)
def test_ellipse_contains_truth_95_percent_of_the_time(bearings_deg):
    """
    Monte Carlo check against known truth: with 5 m range noise, the 95%
    ellipse must contain the true position in about 95% of noisy surveys.
    """
    lat, lon, sigma, trials = -20.0, 100.0, 5.0, 400
    truth = LocalFrame(lat, lon)
    inside = 0
    for seed in range(trials):
        lats, lons, ranges = survey(
            lat, lon, 4000, 6000, noise_m=sigma, seed=seed, bearings_deg=bearings_deg
        )
        fix = locate(lats, lons, ranges, depth_m=4000)
        d = np.array(truth.to_local(fix.lat, fix.lon)[:2])
        k2 = -2 * math.log(1 - 0.95)
        inside += d @ np.linalg.inv(fix.covariance * sigma**2) @ d <= k2
    # Binomial standard deviation is sqrt(0.95 * 0.05 / 400) = 1.1%.
    assert 0.91 < inside / trials < 0.99


# --- Ships in a line and the mirror-image solution ---------------------------


def track_survey(lat, lon, depth_m, east_m, norths_m, bend_m=0.0, noise_m=0.0, seed=0):
    """
    Ships on a north-south track ``east_m`` east of a known release, bowed a
    further ``bend_m`` east at the ends (a parabola). Returns (lats, lons,
    ranges, frame), with ``frame`` centred on the release.
    """
    frame = LocalFrame(lat, lon)
    release = geodetic_to_ecef(lat, lon, -depth_m)
    rng = random.Random(seed)
    span = max(abs(n) for n in norths_m)
    lats, lons, ranges = [], [], []
    for north in norths_m:
        ship_lat, ship_lon, _ = frame.to_geographic(
            east_m + bend_m * (north / span) ** 2, north
        )
        lats.append(ship_lat)
        lons.append(ship_lon)
        ship = geodetic_to_ecef(ship_lat, ship_lon)
        ranges.append(math.dist(ship, release) + rng.gauss(0, noise_m))
    return lats, lons, ranges, frame


def east_north(frame, fix):
    return np.array(frame.to_local(fix.lat, fix.lon)[:2])


@pytest.mark.parametrize(
    ("lat", "lon", "norths"),
    [
        (30.0, 20.0, [-4000, 0, 4000]),
        (30.0, 20.0, [-4000, -2000, 0, 2000, 4000]),
        (-60.0, 179.99, [-4000, 0, 4000]),
    ],
    ids=["three", "five", "southern-antimeridian"],
)
def test_straight_track_gives_truth_and_its_mirror(lat, lon, norths):
    """
    Ships in a line cannot tell which side of it the release is on: the truth
    and its reflection across the track fit equally well, and both must be
    found. (Before the two-sided search, this survey gave a position
    18,500 km away.)
    """
    lats, lons, ranges, frame = track_survey(lat, lon, 4000, 3000, norths)
    fix = locate(lats, lons, ranges, depth_m=4000)
    assert fix.alternative is not None
    found = sorted(
        [east_north(frame, fix), east_north(frame, fix.alternative)],
        key=lambda p: p[0],
    )
    assert found[0] == pytest.approx([0, 0], abs=0.01)  # the truth
    assert found[1] == pytest.approx([6000, 0], abs=0.01)  # its mirror image
    assert fix.rms_m < 0.001 and fix.alternative.rms_m < 0.001


def test_release_directly_under_the_track():
    lats, lons, ranges, frame = track_survey(30.0, 20.0, 4000, 0, [-4000, 0, 4000])
    fix = locate(lats, lons, ranges, depth_m=4000)
    assert east_north(frame, fix) == pytest.approx([0, 0], abs=0.01)
    assert fix.alternative is None  # no other side to be on


@pytest.mark.parametrize("bend_m", [30, 300])
@pytest.mark.parametrize("seed", range(10))
def test_bent_track_picks_the_right_side(bend_m, seed):
    """A track bent by even 30 m over 8 km tells the sides apart, given 5 m noise."""
    lats, lons, ranges, frame = track_survey(
        30.0, 20.0, 4000, 3000, [-4000, 0, 4000], bend_m, noise_m=5.0, seed=seed
    )
    fix = locate(lats, lons, ranges, depth_m=4000)
    assert np.linalg.norm(east_north(frame, fix)) < 50
    assert fix.alternative.rms_m > fix.rms_m


# --- Geometry warnings ---------------------------------------------------------


def codes(fix, sigma=5.0):
    return [w.code for w in geometry_warnings(fix, sigma)]


def test_no_warnings_when_ships_surround_release():
    lats, lons, ranges = survey(30.0, 20.0, depth_m=4000, radius_m=6000, n=4)
    assert codes(locate(lats, lons, ranges, depth_m=4000)) == []


def test_example_survey_has_no_warnings():
    case = json.loads((TESTDATA / "example_equator.json").read_text())
    st = case["stations"]
    fix = locate(
        [s["lat"] for s in st],
        [s["lon"] for s in st],
        [s["slant_range_km"] * 1000 for s in st],
        depth_m=case["depth_km"] * 1000,
    )
    assert codes(fix) == []


def test_bearings_point_from_release_to_ships():
    lats, lons, ranges = survey(
        30.0, 20.0, depth_m=4000, radius_m=6000, bearings_deg=[10, 135, 300]
    )
    fix = locate(lats, lons, ranges, depth_m=4000)
    # survey() places ships with a rough 111 km per degree: about 0.2 deg out.
    assert fix.station_bearings_deg == pytest.approx((10, 135, 300), abs=0.5)


@pytest.mark.parametrize(
    ("bearings_deg", "expected"),
    [
        ([45, 90, 135], ["one_sided"]),  # one side, but a fair spread
        ([75, 90, 105], ["elongated", "one_sided"]),  # one side, narrow spread
    ],
)
def test_one_sided_and_elongated(bearings_deg, expected):
    lats, lons, ranges = survey(
        30.0, 20.0, depth_m=4000, radius_m=6000, bearings_deg=bearings_deg
    )
    assert codes(locate(lats, lons, ranges, depth_m=4000)) == expected


def test_straight_track_warns_of_mirror():
    lats, lons, ranges, _ = track_survey(30.0, 20.0, 4000, 3000, [-4000, 0, 4000])
    warnings = geometry_warnings(locate(lats, lons, ranges, depth_m=4000), 5.0)
    assert warnings[0].code == "mirror"
    assert "6000 m away" in warnings[0].message


def test_mirror_warning_is_trustworthy():
    """
    Monte Carlo against known truth over slightly bent tracks: whenever there
    is no mirror warning the solver must have chosen the right side, and the
    warning must fire for the cases where it chose wrongly.
    """
    quiet = quiet_wrong = wrong = wrong_warned = 0
    for bend_m in (5, 10, 20, 30, 50):
        for seed in range(100):
            lats, lons, ranges, frame = track_survey(
                30.0, 20.0, 4000, 3000, [-4000, 0, 4000], bend_m, 5.0, seed
            )
            fix = locate(lats, lons, ranges, depth_m=4000)
            on_wrong_side = np.linalg.norm(east_north(frame, fix)) > 1000
            warned = "mirror" in codes(fix)
            quiet += not warned
            quiet_wrong += on_wrong_side and not warned
            wrong += on_wrong_side
            wrong_warned += on_wrong_side and warned
    assert quiet > 150  # the test means something: many fixes go unwarned
    assert quiet_wrong == 0
    assert wrong > 20 and wrong_warned == wrong


# --- Hand-written linear algebra (ported line by line to Kotlin) -------------


@pytest.mark.parametrize("n", [2, 3, 4])
def test_spd_solve_and_inverse_match_numpy(n):
    rng = np.random.default_rng(n)
    a = rng.normal(size=(n + 3, n))
    m = a.T @ a  # symmetric positive definite, like J^T J
    b = rng.normal(size=n)
    assert solver._solve_spd(m, b) == pytest.approx(np.linalg.solve(m, b))
    assert solver._inverse_spd(m) == pytest.approx(np.linalg.inv(m))


def test_spd_singular_matrix():
    m = np.array([[1.0, 2.0, 0.0], [2.0, 4.0, 0.0], [0.0, 0.0, 1.0]])
    assert solver._solve_spd(m, np.ones(3)) is None
    assert np.all(np.isinf(solver._inverse_spd(m)))


# --- Fitting depth -------------------------------------------------------------


@pytest.mark.parametrize(
    ("lat", "lon"),
    [(0.0, 77.36), (72.0, 10.0), (-60.0, 179.99)],
    ids=["equator", "arctic", "southern-antimeridian"],
)
def test_fit_depth_recovers_truth_from_a_poor_guess(lat, lon):
    lats, lons, ranges = survey(lat, lon, depth_m=4000, radius_m=6000)
    fix = locate(lats, lons, ranges, depth_m=4300, fit_depth=True)
    assert fix.converged and fix.depth_fitted
    assert fix.depth_m == pytest.approx(4000, abs=0.01)
    assert miss_m(fix, lat, lon) < 0.01


def test_fit_depth_needs_three_ranges():
    lats, lons, ranges = survey(30.0, 20.0, depth_m=4000, radius_m=6000, n=3)
    with pytest.raises(ValueError, match="at least 3 ranges to fit depth"):
        locate(lats[:2], lons[:2], ranges[:2], depth_m=4000, fit_depth=True)


def test_ranges_needed():
    assert ranges_needed() == 3
    assert ranges_needed(fit_depth=True) == 3
    assert ranges_needed(fit_sound_speed=True) == 4
    assert ranges_needed(fit_depth=True, fit_sound_speed=True) == 5


@pytest.mark.parametrize(
    "bearings_deg", [[0, 120, 240], [30, 90, 150]], ids=["surrounded", "one-sided"]
)
def test_three_ranges_fit_depth_from_a_poor_guess(bearings_deg):
    """Close in, a depth 300 m off ruins the fix; fitting it does not."""
    lats, lons, ranges = survey(
        30.0, 20.0, depth_m=4000, radius_m=1600, bearings_deg=bearings_deg
    )
    fitted = locate(lats, lons, ranges, depth_m=3700, fit_depth=True)
    assert fitted.converged
    assert miss_m(fitted, 30.0, 20.0) < 0.01
    assert fitted.depth_m == pytest.approx(4000, abs=0.01)
    assert "no_spare" in codes(fitted)


def test_three_ranges_hide_a_wrong_one():
    """Why "no_spare" warns: the misfit stays zero, a fourth range shows it."""
    lats, lons, ranges = survey(30.0, 20.0, depth_m=4000, radius_m=6000, n=3)
    ranges[0] += 200
    fix = locate(lats, lons, ranges, depth_m=4000, fit_depth=True)
    assert miss_m(fix, 30.0, 20.0) > 100
    assert fix.rms_m < 0.01
    assert codes(fix) == ["no_spare"]

    lats, lons, ranges = survey(30.0, 20.0, depth_m=4000, radius_m=6000, n=4)
    ranges[0] += 200
    checked = locate(lats, lons, ranges, depth_m=4000, fit_depth=True)
    assert checked.rms_m > 50
    assert "no_spare" not in codes(checked)


def test_depth_sigma_only_when_fitted():
    lats, lons, ranges = survey(30.0, 20.0, depth_m=4000, radius_m=6000)
    with pytest.raises(ValueError, match="not fitted"):
        locate(lats, lons, ranges, depth_m=4000).depth_sigma_m(5.0)


@pytest.mark.parametrize("guess_m", [1, 2, 5, 20, 100, 10_000])
@pytest.mark.parametrize(
    ("radius_m", "bearings_deg"),
    [
        (6000, [0, 120, 240]),
        (6000, [0, 90, 180, 270]),
        (1600, [0, 90, 180, 270]),
        (6000, [-45, -15, 15, 45]),
    ],
)
def test_fitted_depth_is_never_above_the_surface(guess_m, radius_m, bearings_deg):
    """
    A release as far above the ships as it is really below them gives almost
    the same ranges. From a very shallow guess the fit could end up there.
    """
    lats, lons, ranges = survey(10, 75, 4000, radius_m, bearings_deg=bearings_deg)
    fix = locate(lats, lons, ranges, depth_m=guess_m, fit_depth=True)
    assert fix.converged
    assert fix.depth_m == pytest.approx(4000, abs=0.1)
    assert fix.rms_m < 0.01


def test_surrounding_ships_fit_depth_at_no_cost_to_position():
    """With a symmetric layout a depth error shifts every range alike."""
    lats, lons, ranges = survey(30.0, 20.0, depth_m=4000, radius_m=6000)
    fitted = locate(lats, lons, ranges, depth_m=4000, fit_depth=True)
    fixed = locate(lats, lons, ranges, depth_m=4000)
    assert fitted.error_ellipse(5.0).semi_major_m == pytest.approx(
        fixed.error_ellipse(5.0).semi_major_m, rel=0.01
    )
    assert fitted.depth_sigma_m(5.0) < 5.0
    assert codes(fitted) == []


@pytest.mark.parametrize(
    "bearings_deg", [None, [30, 75, 120, 165]], ids=["surrounded", "one-sided"]
)
def test_depth_sigma_matches_scatter(bearings_deg):
    """Monte Carlo against known truth: the 95% depth interval holds ~95%."""
    trials, sigma, inside = 300, 5.0, 0
    for seed in range(trials):
        lats, lons, ranges = survey(
            30.0, 20.0, 4000, 6000, noise_m=sigma, seed=seed, bearings_deg=bearings_deg
        )
        fix = locate(lats, lons, ranges, depth_m=4050, fit_depth=True)
        inside += abs(fix.depth_m - 4000) <= 1.96 * fix.depth_sigma_m(sigma)
    assert 0.91 < inside / trials < 0.99


def test_straight_track_cannot_fit_depth():
    """Ranges from a line depend only on (distance from line)^2 + depth^2."""
    lats, lons, ranges, _ = track_survey(
        30.0, 20.0, 4000, 3000, [-4000, -2000, 0, 2000, 4000]
    )
    fix = locate(lats, lons, ranges, depth_m=4100, fit_depth=True)
    assert "depth_poor" in codes(fix)


# --- Fitting a sound-speed factor -----------------------------------------------


def rings(radii, depth_m=4000, factor=1.0, noise_m=0.0, seed=0, lat=30.0, lon=20.0):
    """
    Ships on concentric circles (radius 0: one ship overhead), with every
    range multiplied by ``factor``, as a deck unit with the wrong sound
    speed would report them.
    """
    lats, lons, ranges = [], [], []
    for j, radius in enumerate(radii):
        la, lo, r = survey(
            lat,
            lon,
            depth_m,
            radius,
            n=6 if radius else 1,
            noise_m=noise_m,
            seed=seed * 10 + j,
            bearings_deg=None if radius else [0],
        )
        lats += la
        lons += lo
        ranges += [factor * x for x in r]
    return lats, lons, ranges


@pytest.mark.parametrize(
    ("radii", "fit_depth"),
    [([6000], False), ([6000, 0], True), ([2000, 8000], True)],
    ids=["circle", "circle+overhead+depth", "two-rings+depth"],
)
def test_fit_sound_speed_recovers_truth(radii, fit_depth):
    lats, lons, ranges = rings(radii, factor=1.02)
    # A fitted depth starts from a poor guess; a given one must be right.
    depth_m = 4200 if fit_depth else 4000
    fix = locate(lats, lons, ranges, depth_m, fit_depth=fit_depth, fit_sound_speed=True)
    assert fix.converged and fix.sound_speed_fitted
    assert fix.sound_speed_factor == pytest.approx(1.02, abs=1e-6)
    assert fix.depth_m == pytest.approx(4000, abs=0.01)
    assert miss_m(fix, 30.0, 20.0) < 0.01
    assert codes(fix) == []


def test_ignoring_sound_speed_moves_a_one_sided_fix():
    """Why the factor matters: a 2% error moves a one-sided fix by ~100 m."""
    lats, lons, ranges = survey(
        30.0, 20.0, 4000, 6000, bearings_deg=[30, 60, 90, 120, 150]
    )
    ranges = [1.02 * r for r in ranges]
    assert miss_m(locate(lats, lons, ranges, depth_m=4000), 30.0, 20.0) > 50
    fix = locate(lats, lons, ranges, depth_m=4000, fit_sound_speed=True)
    assert miss_m(fix, 30.0, 20.0) < 0.01


def test_fit_sound_speed_needs_enough_ranges():
    lats, lons, ranges = rings([6000])
    with pytest.raises(ValueError, match="at least 5 ranges to fit depth and sound"):
        locate(
            lats[:4], lons[:4], ranges[:4], 4000, fit_depth=True, fit_sound_speed=True
        )
    with pytest.raises(ValueError, match="sound speed was given, not fitted"):
        locate(lats, lons, ranges, 4000).sound_speed_sigma(5.0)


def test_single_circle_cannot_separate_depth_and_sound_speed():
    """Every ship at one distance: deeper and slower change all ranges alike."""
    lats, lons, ranges = rings([6000], factor=1.02)
    fix = locate(lats, lons, ranges, 4000, fit_depth=True, fit_sound_speed=True)
    assert "sound_speed_poor" in codes(fix)
    assert "depth_poor" in codes(fix)


@pytest.mark.parametrize(
    ("radii", "fit_depth"),
    [([6000, 0], False), ([2000, 8000], True)],
    ids=["depth-given", "depth-fitted"],
)
def test_sound_speed_sigma_matches_scatter(radii, fit_depth):
    """Monte Carlo against known truth: the 95% interval holds ~95%."""
    trials, sigma, inside = 300, 5.0, 0
    for seed in range(trials):
        lats, lons, ranges = rings(radii, factor=1.02, noise_m=sigma, seed=seed)
        fix = locate(
            lats, lons, ranges, 4000, fit_depth=fit_depth, fit_sound_speed=True
        )
        inside += abs(fix.sound_speed_factor - 1.02) <= 1.96 * fix.sound_speed_sigma(
            sigma
        )
    assert 0.91 < inside / trials < 0.99
