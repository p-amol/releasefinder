# Shared test cases

Each JSON file is one survey with its expected result. Both the Python and the
Kotlin test suites load every file here, so a change to the method must keep
both implementations within the stated tolerance.

There are two kinds of case:

- **Real surveys** (`example_*.json`): measured data. The true release
  position is not known, so the expected values are **regression values**:
  what the reference (Python) solver gives. They catch changes, not mistakes.
- **Synthetic surveys** (`synthetic_*.json`): made up around a release
  position we choose, by `make_synthetic.py`. They also record that **truth**,
  so the tests check that the solver finds it.

One CSV file checks reading positions rather than the solver:
`example_equator_degmin.csv` is `example_equator.json`'s survey with the
positions written in degrees and minutes (`-0 00.52026`, converted exactly).
Both apps read it as a survey file and must find that case's expected fix.
The case loaders read only `*.json`, so it is not taken for a case.

## Fields

| Field | Meaning |
|---|---|
| `name`, `description` | What the case is and why it is here |
| `stations` | Ship positions and measured ranges: `lat`, `lon` (degrees), `slant_range_km` |
| `depth_km` | Depth of the release below the transducer; the starting guess if depth is fitted |
| `anchor_drop` | Where the anchor was dropped (`lat`, `lon`), if known |
| `options` | How to call the solver: `fit_depth`, `fit_sound_speed` (default false), and `range_sigma_m`, the range error to assume for the warnings (default 5) |
| `expected` | The solver's result, see below |
| `truth` | Synthetic cases only: the true `lat`, `lon`, `depth_km`, `sound_speed_factor`, and a `tolerance_m` for how close the solver must come, given the noise added to the ranges |
| `prototype` | Only where the old prototype solver applies: its result (`lat`, `lon`, `tolerance_m`, `anchor_offset_m`) |

`expected` holds:

| Field | Meaning |
|---|---|
| `lat`, `lon`, `tolerance_m` | The fix, and how far an implementation may be from it (1 cm: the same method must give the same answer) |
| `depth_km` | The fitted depth, when `fit_depth` is set |
| `sound_speed_factor` | The fitted factor k, when `fit_sound_speed` is set (to within 1e-6) |
| `warnings` | The codes of the geometry warnings, in any order |
| `alternative` | The mirror-image fit (`lat`, `lon`), when the ships are in a line. The two fit equally well, so the fix and the alternative may come out in either order |
| `anchor_offset_m` | Distance from the fix to `anchor_drop` (to within 0.1 m) |

## Regenerating the synthetic cases

From `python/`:

```bash
.venv/bin/python ../testdata/make_synthetic.py
```

This rewrites every `synthetic_*.json`, including its `expected` values,
from the current solver. Do it only when a change to the method is meant to
change the results, and review the differences before committing them.
