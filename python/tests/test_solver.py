import json
import math
import random
from pathlib import Path

import numpy as np
import pytest

from releasefinder.geodesy import LocalFrame, geodetic_to_ecef
from releasefinder.solver import Fix, locate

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
    return Fix(0.0, 0.0, 0.0, np.zeros(3), 1, True, np.array(cov, dtype=float))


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
