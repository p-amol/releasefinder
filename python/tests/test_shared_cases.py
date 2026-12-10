"""
The solver on every shared case in testdata/.

The Kotlin test suite makes the same checks on the same files, so the two
implementations agree. See testdata/README.md for the format.
"""

import math

import pytest

from releasefinder.geodesy import LocalFrame
from releasefinder.solver import geometry_warnings, locate


def solve(case):
    stations = case["stations"]
    options = case.get("options", {})
    return locate(
        [s["lat"] for s in stations],
        [s["lon"] for s in stations],
        [s["slant_range_km"] * 1000 for s in stations],
        depth_m=case["depth_km"] * 1000,
        fit_depth=options.get("fit_depth", False),
        fit_sound_speed=options.get("fit_sound_speed", False),
    )


def distance_m(a, b):
    """Horizontal distance between two objects with .lat/.lon or "lat"/"lon"."""
    lat_a, lon_a = (a["lat"], a["lon"]) if isinstance(a, dict) else (a.lat, a.lon)
    lat_b, lon_b = (b["lat"], b["lon"]) if isinstance(b, dict) else (b.lat, b.lon)
    east, north, _ = LocalFrame(lat_a, lon_a).to_local(lat_b, lon_b)
    return math.hypot(east, north)


def positions_match(fix, first, second, tolerance_m):
    """
    Whether fix and fix.alternative are at ``first`` and ``second``, in either
    order. With ships in a line the two mirror-image fits are equally good, so
    which one comes out as "best" is decided by rounding and may differ
    between implementations.
    """
    alt = fix.alternative
    if alt is None:
        return False
    return (
        distance_m(fix, first) < tolerance_m and distance_m(alt, second) < tolerance_m
    ) or (
        distance_m(fix, second) < tolerance_m and distance_m(alt, first) < tolerance_m
    )


def test_matches_expected(case):
    """Regression: the solver still gives the recorded result."""
    fix = solve(case)
    exp = case["expected"]
    tol = exp["tolerance_m"]

    if "alternative" in exp:
        assert positions_match(fix, exp, exp["alternative"], tol)
    else:
        assert distance_m(fix, exp) < tol
    if "depth_km" in exp:
        assert fix.depth_m == pytest.approx(exp["depth_km"] * 1000, abs=tol)
    if "sound_speed_factor" in exp:
        assert fix.sound_speed_factor == pytest.approx(
            exp["sound_speed_factor"], abs=1e-6
        )
    if "warnings" in exp:
        sigma = case.get("options", {}).get("range_sigma_m", 5.0)
        codes = [w.code for w in geometry_warnings(fix, sigma)]
        assert sorted(codes) == sorted(exp["warnings"])
    if "anchor_offset_m" in exp:
        offset = distance_m(fix, case["anchor_drop"])
        assert offset == pytest.approx(exp["anchor_offset_m"], abs=0.1)


def test_close_to_truth(synthetic_case):
    """Known truth: the solver lands near the true release position."""
    case = synthetic_case
    fix = solve(case)
    truth = case["truth"]
    tol = truth["tolerance_m"]
    if "mirror" in case["expected"].get("warnings", []):
        # The truth is one of the two mirror-image fits.
        found = [fix, fix.alternative]
        assert min(distance_m(f, truth) for f in found) < tol
    else:
        assert distance_m(fix, truth) < tol
    if "depth_km" in truth and case["options"].get("fit_depth"):
        assert fix.depth_m == pytest.approx(truth["depth_km"] * 1000, abs=tol)


def test_degree_minute_csv_gives_the_example_fix():
    """
    testdata/example_equator_degmin.csv is example_equator.json written in
    degrees and minutes: reading it must give the same fix. Kotlin reads the
    same file.
    """
    import json
    from pathlib import Path

    import pandas as pd

    from releasefinder.app import check_rows

    testdata = Path(__file__).resolve().parents[2] / "testdata"
    case = json.loads((testdata / "example_equator.json").read_text())
    df = pd.read_csv(testdata / "example_equator_degmin.csv", dtype=str)
    kept, problems = check_rows(df)
    assert problems == []
    fix = locate(
        list(kept["Latitude"]),
        list(kept["Longitude"]),
        [r * 1000 for r in kept["Distance (km)"]],
        depth_m=case["depth_km"] * 1000,
    )
    exp = case["expected"]
    assert distance_m(fix, exp) < exp["tolerance_m"]
