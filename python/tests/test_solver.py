import json
import math
import random
from pathlib import Path

import pytest

from releasefinder.geodesy import geodetic_to_ecef
from releasefinder.solver import locate

TESTDATA = Path(__file__).resolve().parents[2] / "testdata"


def survey(lat, lon, depth_m, radius_m, n=6, noise_m=0.0, seed=0):
    """
    Ship positions on a circle around a known release, with exact slant ranges.

    Ranges are straight-line ECEF distances, computed independently of the
    solver's local frame. Returns (lats, lons, ranges).
    """
    rng = random.Random(seed)
    release = geodetic_to_ecef(lat, lon, -depth_m)
    m_per_deg_lat = 111_000.0
    m_per_deg_lon = 111_000.0 * math.cos(math.radians(lat))
    lats, lons, ranges = [], [], []
    for k in range(n):
        angle = 2 * math.pi * k / n + 0.3
        ship_lat = lat + radius_m * math.sin(angle) / m_per_deg_lat
        ship_lon = lon + radius_m * math.cos(angle) / m_per_deg_lon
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
