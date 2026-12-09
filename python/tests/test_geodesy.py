import math
import random

import pytest

from releasefinder.geodesy import LocalFrame, ecef_to_geodetic, geodetic_to_ecef


def test_equatorial_radius():
    x, y, z = geodetic_to_ecef(0.0, 0.0)
    assert (x, y, z) == pytest.approx((6378137.0, 0.0, 0.0))


@pytest.mark.parametrize("lat", [-89.9, -60.0, 0.0, 30.0, 70.0, 89.99])
@pytest.mark.parametrize("lon", [-179.99, 0.0, 77.36, 179.99])
def test_ecef_round_trip(lat, lon):
    back = ecef_to_geodetic(*geodetic_to_ecef(lat, lon, -4744.0))
    assert back == pytest.approx((lat, lon, -4744.0), abs=1e-6)


def test_short_latitude_step_at_equator():
    # WGS84: one degree of latitude at the equator is 110574.3 m long
    frame = LocalFrame(0.0, 77.0)
    _, north, _ = frame.to_local(0.01, 77.0)
    assert north == pytest.approx(1105.743, abs=0.01)


def test_axes_point_east_north_up():
    frame = LocalFrame(45.0, 10.0)
    east, north, _ = frame.to_local(45.0, 10.001)
    assert east > 0 and abs(north) < 0.01
    east, north, _ = frame.to_local(45.001, 10.0)
    assert north > 0 and abs(east) < 0.01
    *_, up = frame.to_local(45.0, 10.0, h=-100.0)
    assert up == pytest.approx(-100.0)


@pytest.mark.parametrize("lat0", [0.0, 45.0, 70.0, 89.9])
def test_local_round_trip(lat0):
    frame = LocalFrame(lat0, 179.99)
    rng = random.Random(1)
    for _ in range(50):
        lat = lat0 + rng.uniform(-0.04, 0.04)
        lat = max(min(lat, 89.999), -89.999)
        lon = (179.99 + rng.uniform(-0.04, 0.04) + 180) % 360 - 180
        back = frame.to_geographic(*frame.to_local(lat, lon, -3000.0))
        assert back == pytest.approx((lat, lon, -3000.0), abs=1e-6)


@pytest.mark.parametrize("lat0", [0.0, 45.0, 70.0, 80.0])
def test_distances_match_geodesic(lat0):
    """Within a survey area, straight-line distances agree with the exact geodesic."""
    pyproj = pytest.importorskip("pyproj")
    geod = pyproj.Geod(ellps="WGS84")
    frame = LocalFrame(lat0, 179.99)  # also exercises the ±180° meridian
    rng = random.Random(0)
    for _ in range(200):
        points = []
        for _ in range(2):
            lon, lat, _ = geod.fwd(
                179.99, lat0, rng.uniform(0, 360), rng.uniform(0, 5000)
            )
            points.append((lat, lon))
        (lat1, lon1), (lat2, lon2) = points
        _, _, geodesic = geod.inv(lon1, lat1, lon2, lat2)
        chord = math.dist(frame.to_local(lat1, lon1), frame.to_local(lat2, lon2))
        assert chord == pytest.approx(geodesic, abs=0.002)  # 2 mm over up to 10 km


def test_centre_straddling_the_antimeridian():
    frame = LocalFrame.centred_on([0.0, 0.0], [179.9, -179.9])
    assert abs(frame.lon0) == pytest.approx(180.0)
