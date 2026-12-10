# 10. Tests

**Files:** `python/tests/` (`conftest.py`, `test_geodesy.py`,
`test_triangulation.py`, `test_solver.py`, `test_shared_cases.py`,
`test_plot.py`, `test_app.py`) and the shared cases in `testdata/`.

A test is a small program that runs part of the code and checks the result.
When you change something, the tests tell you within seconds whether you
broke anything. In this repository they also do a second job: they are the
evidence that the maths is right.

## Running them

From `python/`:

```bash
.venv/bin/python -m pytest -q -p no:warnings                       # all the tests
.venv/bin/python -m pytest -q tests/test_geodesy.py                # one file
.venv/bin/python -m pytest -q tests/test_solver.py -k ellipse      # names containing "ellipse"
```

`-q` means quiet (one dot per passing test), and `-p no:warnings` hides
warnings from libraries. The tests run in a few seconds.

## How pytest finds and runs tests

[pytest](https://docs.pytest.org) looks in `tests/` (set in `pyproject.toml`)
for files named `test_*.py` and, inside them, functions named `test_*`. Each
function is one test. It passes if it finishes, and fails if an `assert` is
false or an unexpected error is raised:

```python
def test_equatorial_radius():
    x, y, z = geodetic_to_ecef(0.0, 0.0)
    assert (x, y, z) == pytest.approx((6378137.0, 0.0, 0.0))
```

A few tools appear again and again:

- **`pytest.approx`**: computed decimals are rarely exactly equal, so compare
  within a tolerance: `== pytest.approx(4000, abs=0.01)` means "within 1 cm".
- **`pytest.raises`**: checks that bad input is refused with the right
  message:

  ```python
  with pytest.raises(ValueError, match="at least 3"):
      locate([0.0, 0.01], [0.0, 0.01], [5000.0, 5000.0], depth_m=4000)
  ```

- **`@pytest.mark.parametrize`**: runs one test several times with different
  inputs. `test_recovers_exact_position` runs at the equator, mid-latitude,
  the Arctic and across ±180°: four tests from one function. Stacking two
  decorators gives every combination: `test_ecef_round_trip` tries 6 latitudes
  × 4 longitudes = 24 cases.
- **Fixtures**: `conftest.py` defines a fixture called `case`, parametrized
  over every JSON file in `testdata/`. Any test that takes an argument named
  `case` runs once per file, with that file's contents. Adding a new survey to
  `testdata/` automatically tests it. Two more fixtures pick out some of the
  files: `synthetic_case` (cases with a known truth) and `prototype_case`
  (cases with a recorded result for the old prototype).
- **`pytest.importorskip`**: skips a test if an optional library (pyproject,
  Streamlit's test tools) is missing, instead of failing.

## Two kinds of expected answer

### Regression values

`testdata/example_equator.json` records the answer the solver gave
(`"expected": {"lat": 0.003617266, ...}`). `test_shared_cases.py` checks
that it still gives it, to within 1 cm. This catches *changes*, but not
whether the answer was right in the first place. The true position of that
release is not known. That is why `testdata/README.md` calls these
"regression values". (The file also keeps the old prototype's answer, in a
`prototype` block, which `test_triangulation.py` checks.)

### Known truth: synthetic surveys

To check the maths itself we need surveys where we **know** the answer. The
helpers in `test_solver.py` make them:

- `survey(lat, lon, depth, radius, ...)` places ships on a circle around a
  chosen release (or at chosen bearings);
- `track_survey(...)` places them on a straight or bent track;
- `rings(...)` places them on several circles, optionally with every range
  scaled (a wrong sound speed).

Each computes the ranges as straight-line distances in ECEF (chapter 2),
**independently of the solver's own frame and formulas**. If the solver
reproduced its own bugs in its test data, the tests would pass anyway. Using a
separate route to the truth avoids that.

With exact ranges the solver must recover the truth to millimetres
(`test_recovers_exact_position`). With added noise it must land close
(`test_noisy_ranges_good_geometry`).

### Statistical tests: the Monte Carlo method

Some claims are about *probabilities*. "The 95% ellipse contains the truth
95% of the time" cannot be checked with one survey. So
`test_ellipse_contains_truth_95_percent_of_the_time` solves 400 noisy surveys
and counts.

It cannot demand exactly 95%. With 400 tries, chance alone moves the
count by about ±1.1% (the binomial standard deviation, √(0.95 × 0.05 / 400)).
So the test accepts 91–99%, a band of about ±3.5 standard deviations. It is
wide enough not to fail by bad luck and narrow enough to catch a real mistake.
(If the ellipse were 20% too small, coverage would drop to about 85%.)

The noise uses fixed **seeds** (`random.Random(seed)`), so the "random" numbers
are the same on every run, and a test that passes today passes tomorrow.

The same approach checks the depth and sound-speed uncertainties and the
mirror warning (chapter 7).

## Testing internal helpers

`_solve_spd` and `_inverse_spd` (chapter 5) are compared directly against
NumPy on random matrices. These hand-written routines will be copied to
Kotlin, so it is worth knowing that they are exactly right.

## The app test

`test_app.py` runs the whole Streamlit app **without a browser**, using
Streamlit's `AppTest`: it "clicks" the Calculate button and checks that the
displayed position is the expected one and that no error appeared. This kind
of quick end-to-end check is called a *smoke test*.

The app's own helpers are tested directly, as plain functions, because that
is quicker and more precise than clicking through the app: `check_rows`
(rows that cannot be used) and `radius_advice` (the survey-radius note), see
chapter 9. `test_plot.py` draws the map and the 3-D view for every shared
case, and reads the 3-D coordinates back out of the figure.

## Testing that nothing goes online

The app must work at sea, with no internet. "It worked on my computer" proves
little, because a library may have downloaded and saved its data there long
ago. So the map and app tests take the `no_network` fixture from
`conftest.py`, which makes any attempt to reach another computer fail.

It uses pytest's `monkeypatch`: for the length of one test, it swaps a
function inside a library for one of ours, and puts the original back
afterwards. Almost every network connection in Python goes through one of three
functions in the standard `socket` module, so those are the ones replaced:

- `socket.getaddrinfo`, which looks up a name such as a map-data server
  and returns its address: refused for any name but `localhost`;
- `socket.socket.connect` and `connect_ex`, which open a connection to an
  address: refused unless the address is this computer (a *loopback*
  address such as 127.0.0.1).

Connections inside the computer are still allowed, and that matters:
Streamlit's test runner talks to itself over a local socket pair. The first
version of the fixture blocked *all* sockets, passed on this computer and
failed on GitHub's, whose newer Streamlit needs that local pair. Two tests
now check the fixture itself: that it blocks another computer, and that it
lets local channels through.

## A crash the tests could not see

Once the app crashed for real while all the tests passed. After one
calculation, the next click (switching to the 3-D view) killed the whole
program: no Python error message, just gone. That is a **segmentation
fault**: compiled code (here inside pyarrow, the library Streamlit uses to
send tables to the browser) read memory it should not, and the operating
system stopped the process. Python's `try`/`except` cannot catch it.

The bug was in pyarrow 25.0.0, and it only struck when pyarrow was first
used on Streamlit's background thread, which is how a real Streamlit server
runs the script. Under pytest that never happens first, so the in-process
app tests passed.

Two lessons, and what was done about each:

- **Test the way the program really runs.** `tests/test_app_process.py`
  starts a *fresh* Python process (`subprocess.run`) that runs the app three
  times with calculations. If that process dies, only the child is lost;
  pytest survives and reports the code it died with (−11 means a
  segmentation fault). Run with pyarrow 25.0.0, the test fails; with 25.0.1
  or later, it passes.
- **Say which versions are known to be bad.** `pyproject.toml` lists
  `"pyarrow!=25.0.0"`. Installing the package (`pip install -e .`) then
  replaces a broken pyarrow automatically.

How it was found: the crash was reproduced in a small script, then narrowed
down by changing one thing at a time (*bisecting*): which view, which
step, which library version. Each check took seconds, and together they
pointed at a single release of a single library.

## The same cases for Kotlin

The Android app has its own Kotlin tests that load the **same** `testdata/`
files (`SharedCasesTest.kt`, chapter 14). Both implementations pass the same
cases, so they agree.

Besides the real example, `testdata/` holds six **synthetic** cases, made by
`testdata/make_synthetic.py` in the same spirit as the test helpers above: a
chosen release, exact ranges computed in ECEF, 5 m of noise from a fixed seed.

| Case | What it covers | Expected warnings |
|---|---|---|
| `synthetic_surrounded` | good geometry | none |
| `synthetic_one_sided` | three ships all to the east | `elongated`, `one_sided` |
| `synthetic_straight_track` | ships in a line | `mirror`, `one_sided` |
| `synthetic_antimeridian` | ships straddling ±180° at 60°S | none |
| `synthetic_fit_depth` | depth fitted, from a wrong starting depth | none |
| `synthetic_sound_speed` | depth and a 1.5% sound-speed error fitted | none |

Each file records two answers, and `test_shared_cases.py` checks both:

- `expected`: what the Python solver gives, to within **1 cm**. Python and
  Kotlin run the same method, so they must agree this closely.
- `truth`: where the release really is, with a looser tolerance (the 99.9%
  error ellipse), because the added noise moves the answer by a few metres.

For the straight track, the two mirror-image fits are exactly equally good, so
which comes out first is decided by rounding, and Python and Kotlin may
differ. The test accepts them in either order. The file format is described in
`testdata/README.md`.

## Try it yourself

1. Run all the tests and see a row of dots, one per test (167 at the end of
   step 2).
2. Break something on purpose. In `solver.py`, change the 95% factor in
   `error_ellipse` by editing `k = math.sqrt(-2 * math.log(1 - confidence))` to
   `k = 1.96`. Run `pytest -q tests/test_solver.py -k ellipse`. Three tests
   fail: the ones that check the ellipse arithmetic on hand-made covariances.
   Notice that the Monte Carlo coverage test still passes. It builds its check
   from `fix.covariance` directly, not from `error_ellipse()`, so it guards a
   different part of the code. Each test protects something specific; reading
   which ones fail tells you where the problem is. Undo the change afterwards
   (`git checkout -- src/releasefinder/solver.py`).

Next: [11. Tooling and workflow](11-tooling-and-workflow.md)
