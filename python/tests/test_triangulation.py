import pytest

from releasefinder.triangulation import (
    find_optimal_location,
    great_circle_distance,
    horizontal_distances,
)


def test_one_degree_of_latitude():
    # Mean Earth radius 6371.009 km -> 111.195 km per degree
    assert great_circle_distance(0, 0, 1, 0) == pytest.approx(111.195, abs=1e-3)


def test_distance_is_symmetric():
    a = great_circle_distance(10.0, 77.0, 10.5, 77.4)
    b = great_circle_distance(10.5, 77.4, 10.0, 77.0)
    assert a == pytest.approx(b)


def test_horizontal_distance_from_slant_range():
    assert horizontal_distances([5.0], [3.0]) == pytest.approx([4.0])
    assert horizontal_distances([2.5], [0.0]) == pytest.approx([2.5])


def test_depth_greater_than_range_is_rejected():
    with pytest.raises(ValueError, match="row\\(s\\) 2"):
        horizontal_distances([5.0, 1.0], [3.0, 2.0])


def test_shared_case(prototype_case):
    """The prototype, on the shared cases that record a result for it."""
    case = prototype_case
    locations = [(s["lat"], s["lon"]) for s in case["stations"]]
    slant = [s["slant_range_km"] for s in case["stations"]]
    distances = horizontal_distances(slant, [case["depth_km"]] * len(slant))

    lat, lon = find_optimal_location(locations, distances)

    exp = case["prototype"]
    miss_m = great_circle_distance(lat, lon, exp["lat"], exp["lon"]) * 1e3
    assert miss_m < exp["tolerance_m"]

    if "anchor_offset_m" in exp:
        anchor = case["anchor_drop"]
        offset_m = great_circle_distance(lat, lon, anchor["lat"], anchor["lon"]) * 1e3
        assert offset_m == pytest.approx(exp["anchor_offset_m"], abs=exp["tolerance_m"])
