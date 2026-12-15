"""
Make the synthetic shared test cases (synthetic_*.json).

Each case is a survey made up around a release position we choose (the
"truth"). Ranges are straight-line distances in ECEF, computed with
releasefinder.geodesy and not with the solver's own formulas, plus Gaussian
noise from a fixed seed, so the files never change unless this script does.

The `expected` values are what the current solver gives on the stored (rounded)
data. Run from python/:

    .venv/bin/python ../testdata/make_synthetic.py
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

from releasefinder.geodesy import LocalFrame, geodetic_to_ecef
from releasefinder.solver import geometry_warnings, locate

HERE = Path(__file__).resolve().parent
SIGMA_M = 5.0  # range noise added, and assumed for the warnings


def ring(radius_m, bearings_deg):
    """Ship offsets (east, north) in metres at the given bearings from the release."""
    return [
        (radius_m * math.sin(math.radians(b)), radius_m * math.cos(math.radians(b)))
        for b in bearings_deg
    ]


def every(n, start=0.0):
    """n bearings evenly spread round the circle."""
    return [start + 360 * k / n for k in range(n)]


CASES = [
    {
        "name": "synthetic_surrounded",
        "description": "Six ships on a 6 km circle round a release 4000 m down at "
        "45N 30W, with 5 m range noise. Good geometry: no warnings.",
        "truth": {"lat": 45.0, "lon": -30.0, "depth_km": 4.0},
        "ships": ring(6000, every(6, 10)),
    },
    {
        "name": "synthetic_one_sided",
        "description": "Three ships all to the east (bearings 75-105 deg) of a "
        "release 4000 m down at 20S 100E. Weak geometry: a long, thin error "
        "ellipse, and every range from one side.",
        "truth": {"lat": -20.0, "lon": 100.0, "depth_km": 4.0},
        "ships": ring(6000, [75, 90, 105]),
    },
    {
        "name": "synthetic_straight_track",
        "description": "Five ships on a straight north-south track 3 km east of "
        "a release 4000 m down at 30N 20E. The release and its mirror image "
        "across the track fit equally well.",
        "truth": {"lat": 30.0, "lon": 20.0, "depth_km": 4.0},
        "ships": [(3000, n) for n in (-4000, -2000, 0, 2000, 4000)],
    },
    {
        "name": "synthetic_antimeridian",
        "description": "Five ships round a release at 60S, 0.01 deg west of the "
        "180 deg meridian, so the ships straddle +-180 deg longitude.",
        "truth": {"lat": -60.0, "lon": 179.99, "depth_km": 4.5},
        "ships": ring(5000, every(5, 20)),
    },
    {
        "name": "synthetic_fit_depth",
        "description": "Depth fitted: six ships on a 5 km circle plus one nearly "
        "overhead, release 3500 m down at 72N 10E; the solver starts from "
        "3700 m.",
        "truth": {"lat": 72.0, "lon": 10.0, "depth_km": 3.5},
        "ships": [*ring(5000, every(6)), (150, -100)],
        "depth_guess_km": 3.7,
        "options": {"fit_depth": True},
    },
    {
        "name": "synthetic_sound_speed",
        "description": "Depth and sound-speed factor fitted: every range 1.5% "
        "long (true sound speed 1.5% slower than the deck unit assumes). Ships "
        "on 2 km and 8 km circles plus one nearly overhead, release 4700 m down "
        "at 10N 70E; the solver starts from 4800 m.",
        "truth": {
            "lat": 10.0,
            "lon": 70.0,
            "depth_km": 4.7,
            "sound_speed_factor": 1.015,
        },
        "ships": [*ring(2000, every(6)), *ring(8000, every(6, 30)), (100, 80)],
        "depth_guess_km": 4.8,
        "options": {"fit_depth": True, "fit_sound_speed": True},
    },
    {
        "name": "synthetic_three_ranges_fit_depth",
        "description": "Depth fitted from only three ranges, taken close in "
        "(1.6 km circle) round a release 4000 m down at 2N 77E; the solver "
        "starts from 3700 m. Nothing is left over to check the fit.",
        "truth": {"lat": 2.0, "lon": 77.0, "depth_km": 4.0},
        "ships": ring(1600, every(3, 40)),
        "depth_guess_km": 3.7,
        "options": {"fit_depth": True},
    },
]


def make(spec, seed):
    truth = spec["truth"]
    frame = LocalFrame(truth["lat"], truth["lon"])
    release = geodetic_to_ecef(truth["lat"], truth["lon"], -truth["depth_km"] * 1000)
    factor = truth.get("sound_speed_factor", 1.0)
    rng = random.Random(seed)
    stations = []
    for east, north in spec["ships"]:
        lat, lon, _ = frame.to_geographic(east, north)
        lon = (lon + 180) % 360 - 180
        distance = math.dist(geodetic_to_ecef(lat, lon), release)
        measured = factor * distance + rng.gauss(0, SIGMA_M)
        stations.append(
            {
                "lat": round(lat, 9),
                "lon": round(lon, 9),
                "slant_range_km": round(measured / 1000, 6),  # to the millimetre
            }
        )
    options = {
        "fit_depth": False,
        "fit_sound_speed": False,
        **spec.get("options", {}),
        "range_sigma_m": SIGMA_M,
    }
    depth_km = spec.get("depth_guess_km", truth["depth_km"])

    # Solve the data exactly as stored, as the tests will.
    fix = locate(
        [s["lat"] for s in stations],
        [s["lon"] for s in stations],
        [s["slant_range_km"] * 1000 for s in stations],
        depth_m=depth_km * 1000,
        fit_depth=options["fit_depth"],
        fit_sound_speed=options["fit_sound_speed"],
    )
    warnings = sorted(w.code for w in geometry_warnings(fix, SIGMA_M))
    expected = {
        "lat": round(fix.lat, 9),
        "lon": round(fix.lon, 9),
        "tolerance_m": 0.01,
        "warnings": warnings,
    }
    if options["fit_depth"]:
        expected["depth_km"] = round(fix.depth_m / 1000, 7)
    if options["fit_sound_speed"]:
        expected["sound_speed_factor"] = round(fix.sound_speed_factor, 8)
    if "mirror" in warnings:
        expected["alternative"] = {
            "lat": round(fix.alternative.lat, 9),
            "lon": round(fix.alternative.lon, 9),
        }

    # How close to the truth the solver must come: the 99.9% error ellipse
    # (and 3.3 sigma for a fitted depth), so noise alone almost never fails it.
    tolerance = fix.error_ellipse(SIGMA_M, 0.999).semi_major_m
    if options["fit_depth"]:
        tolerance = max(tolerance, 3.3 * fix.depth_sigma_m(SIGMA_M))
    truth_out = {**truth, "tolerance_m": math.ceil(tolerance)}

    return {
        "name": spec["name"],
        "description": spec["description"],
        "depth_km": depth_km,
        "stations": stations,
        "options": options,
        "truth": truth_out,
        "expected": expected,
    }


def write(case):
    path = HERE / f"{case['name']}.json"
    text = json.dumps(case, indent=2, ensure_ascii=False)
    # One station per line reads better than one number per line.
    lines = ",\n    ".join(json.dumps(s) for s in case["stations"])
    start = text.index('"stations": [')
    end = text.index("]", start) + 1
    text = text[:start] + f'"stations": [\n    {lines}\n  ]' + text[end:]
    json.loads(text)  # still valid
    path.write_text(text + "\n")
    print(f"wrote {path.name}: warnings {case['expected']['warnings']}")


if __name__ == "__main__":
    for seed, spec in enumerate(CASES, start=1):
        write(make(spec, seed))
