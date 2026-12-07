# Shared test cases

Each JSON file is one survey with its expected result. Both the Python and the
Kotlin test suites load every file here, so a change to the method must keep
both implementations within the stated tolerance.

Fields:

- `stations`: ship positions and measured slant ranges (`lat`, `lon` in
  degrees, `slant_range_km`).
- `depth_km`: vertical distance from transducer to release.
- `anchor_drop`: where the anchor was dropped (`lat`, `lon`), if known.
- `expected`: the solver's result (`lat`, `lon`) and `tolerance_m`, plus
  `anchor_offset_m` if `anchor_drop` is given.

Expected values are regression values from the reference (Python) solver,
not ground truth: the true release position is not known.
