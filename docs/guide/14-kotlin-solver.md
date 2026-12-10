# 14. The solver in Kotlin, and proving it agrees

`solver.py` (chapter 5) now has a Kotlin twin,
`android/core/src/main/kotlin/io/github/pamol/releasefinder/core/Solver.kt`.
This chapter covers what changed in translation, and how we know the two give
the same answers. It assumes chapters 5 and 13.

The port covers all of `solver.py`: `locate()` and everything it calls
(the first estimates, Levenberg–Marquardt, the mirror-image search, and the
covariance matrix), the error ellipse, the depth and sound-speed sigmas, and
`geometryWarnings()`.

## From NumPy arrays to plain arrays

The Python solver uses NumPy for vectors and matrices. Kotlin has no NumPy,
and we do not want a library (it would also have to exist, and agree, on the
phone), so:

| Python (NumPy) | Kotlin |
|---|---|
| vector `np.array([e, n, u])` | `DoubleArray`: `doubleArrayOf(e, n, u)` |
| matrix, shape (n, 4) | `Array<DoubleArray>`: an array of rows |
| `a @ b` (vectors) | the helper `dot(a, b)` |
| `jac.T @ jac` | the helper `gram(jac)` |
| `jac.T @ residuals` | the helper `transposeTimes(jac, residuals)` |
| `np.mean(x)` | `x.average()` |
| `np.sum(x**2)` | `x.sumOf { it * it }` |

Where NumPy does a whole array in one expression, Kotlin often has a loop or
`DoubleArray(n) { i -> … }` ("an array of n numbers, the i-th being …").
`predictedRanges` shows this best: NumPy's `diff[:, :2] + diff[:, 2:3] *
up_slope` becomes a `for` loop over the ships that fills one row of the
Jacobian at a time. Same arithmetic, written out.

The helpers are at the bottom of `Solver.kt`, all `private`: four short
functions, about 20 lines. That is the whole cost of "no library".

## The one real change: `lstsq`

`_first_estimates` calls `np.linalg.lstsq` to solve the over-determined
linear system `a p = rhs` (more ships than unknowns) by least squares.
NumPy does that with a singular value decomposition (SVD), which is not short
to write by hand. With only two unknowns there is a simpler route, the
**normal equations** (chapter 4):

    (aᵀ a) p = aᵀ rhs

a 2 × 2 system, solved with the `solveSpd` that the refinement already uses.
The normal equations are less accurate than SVD when the problem is nearly
degenerate, but that case (ships in a line) takes the other branch of the
`if`, and this result is only the *starting point*: Levenberg–Marquardt then
refines it to the same minimum either way. If every ship were at one spot,
`aᵀ a` is zero; `lstsq` would return the frame's origin, which is the centre
of the ships, so the Kotlin starts there too.

## Smaller translation points

- **`?: break`.** In `refine`, a singular matrix ends the loop:
  ```kotlin
  val step = solveSpd(damped, transposeTimes(current.jacobian, current.residuals))
      ?: break // a direction with no information: cannot step
  ```
  `solveSpd` returns `DoubleArray?` (an array, or `null`). `?:` ("Elvis")
  means "if the left side is null, do the right side". Python writes
  `if step is None: break` on the next line; Kotlin can say it in one.
  After this line `step` is known not to be null, so the compiler lets you
  use it without further checks.
- **Python's `% 360` is `mod(360.0)`**, again (chapter 13), in the station
  bearings.
- **`ValueError` becomes `IllegalArgumentException`**, thrown by `require`,
  with the same messages ("need at least 4 ranges to fit depth, got 3").
- **`Fix` is a plain class, not a data class.** A data class compares by
  value, but for arrays Kotlin compares *identity* (is it the same array
  object?), so the generated comparison would be misleading.
- **`internal`** marks the helper functions (`refine`, `firstEstimates`, …):
  visible to the whole `core` module, including its tests, but not to the
  app. Python marks the same functions private by convention, with a leading
  underscore.
- **Floating-point order.** Where it costs nothing, the Kotlin does the
  arithmetic in the same order as the Python (for example
  `scale * ((d0 + d2 * slope) / r)`, not `scale * (d0 + d2 * slope) / r`),
  so the results agree to the last digits.

## The error ellipse and the sigmas

Chapter 6 derives these. All the maths was already done by `locate()`: the
covariance matrix. What is left is arithmetic on it, so the Kotlin
`errorEllipse`, `depthSigmaM` and `soundSpeedSigma` are short methods on
`Fix`, as in Python. Points of translation:

- **`ErrorEllipse` is a `data class`.** It holds only numbers, so the
  generated `equals()` compares what you would expect (unlike `Fix`, above),
  and `toString()` prints every field, which helps when a test fails.
- **`% 180` is `mod(180.0)`** again, for the ellipse's azimuth.
- **Unpacking a list.**
  `val (a, b, c) = horizontal.map { it * rangeSigmaM * rangeSigmaM }` gives
  the three numbers names, as Python's
  `(a, b), (_, c) = horizontal * range_sigma_m**2` does. Kotlin can unpack lists and
  `Triple`s like this (up to five elements), but not nested ones, so the
  Kotlin first picks out the three distinct numbers of the symmetric 2×2
  block.
- **No `np.linalg.inv` in the tests.** The Monte Carlo ellipse test needs
  `dᵀ C⁻¹ d`; it uses the solver's own `inverseSpd`, already tested against
  the definition of an inverse.

The tests are the Python ones: four with a chosen covariance (axes, rotation
to 45°, scaling with sigma and confidence, an unconstrained direction), two
with real surveys (round when surrounded, long north–south when the ships are
all east), and the **Monte Carlo** checks against known truth: across
hundreds of noisy surveys, the 95% ellipse and the 95% depth and sound-speed
intervals must contain the truth between 91% and 99% of the time. Kotlin's
random numbers are not Python's, so these are genuinely new trials of the
same claim, not copies of Python's results.

To see that the Monte Carlo tests have teeth: forgetting to multiply by the
range sigma in `Fix.sigma` (so every interval is computed for 1 m of noise
instead of 5 m) fails exactly those four tests.

## The geometry warnings

`geometryWarnings(fix, rangeSigmaM)` is chapter 7's `geometry_warnings`,
check for check, with the same four limits as `const val`s and the same
codes (`"mirror"`, `"one_sided"`, …), because programs and the shared cases
compare the codes. Two points of translation:

- **Numbers in messages: `Locale.ROOT`.** Python's `f"{x:.0f}"` always
  writes a decimal point. Kotlin's `"%.0f".format(x)` uses the phone's
  language settings, so a phone set to German would say "30,123456" and a
  position copied from the message would be wrong. The helper `fixed()`
  formats with `Locale.ROOT`, which never changes, and the Kotlin-only test
  `messagesIgnoreThePhonesLocale` switches the default to German to check.
- **The bearing gaps** read almost like the Python:
  `bearings.drop(1) + bearings.take(1)` is `bearings[1:] + bearings[:1]`,
  and `zip(following) { a, b -> (b - a).mod(360.0) }` pairs and subtracts in
  one step.

The warning tests are the Python ones. `SharedCasesTest` now also compares
each case's warning codes with `expected.warnings`, so both implementations
must warn about the same surveys. (Two Python tests are not ported on their
own, because the shared cases already cover them: the real survey's
closeness to the prototype and its lack of warnings.)

One test differs on purpose. Mutation checks (break the code on purpose, see
that a test fails) found that dividing the mirror test's `delta` by σ instead
of σ², a threshold 5 times too lax, passed every Kotlin test. Python's
`test_mirror_warning_is_trustworthy` catches it, but only because of which
random numbers its seeds happen to give; with Kotlin's numbers, seeds 0–99
let it through, while 100–499 mostly catch it. So the Kotlin test runs
500 seeds per bend, not 100 (still under a tenth of a second), with Python's
thresholds scaled to match.

## The tests

Two test classes:

**`SolverTest.kt`**: the tests of `test_solver.py` that need only `locate()`,
with the same names: exact recovery at four latitudes (including across
±180°), noisy ranges, a ship overhead with a range shorter than the depth,
straight tracks and their mirror images, bent tracks, depth and sound-speed
fitting, and the error messages. The helpers `survey()`, `trackSurvey()` and
`rings()` are ports of the Python ones: they build ranges around a release we
choose, in ECEF, independently of the solver.

Two differences from Python:

- **Random numbers.** Kotlin uses
  `java.util.SplittableRandom(seed).nextGaussian()`. It produces different
  numbers from Python's `random.gauss` with the same seed, so the noisy tests
  check the same *statistics* (the fix is within 50 m, the misfit reflects
  5 m of noise), never exact values.

  Not `java.util.Random`, the better-known class: it barely mixes its seed,
  so for seeds 0, 1, 2, … its first draws are alike. Over seeds 0–99 the
  first `nextGaussian()` averaged 0.89 with a spread of 0.64, where real
  Gaussian noise gives 0 and 1. A Monte Carlo test running one survey per
  seed then adds nearly the same "noise" to the first ship every time. The
  mirror-warning test caught it: only 14 of 500 noisy surveys landed on the
  wrong side, where Python gets 48–70. `SplittableRandom` scrambles its seed
  (over 10 000 seeds: mean 0.00, spread 1.00) and gives 48. The lesson:
  before trusting a Monte Carlo test, check that its random numbers are
  random *across the trials*, not only within one run.
- **The linear algebra test.** Python compares `_solve_spd` with
  `numpy.linalg.solve`. Kotlin has nothing to compare with, so it checks the
  definitions instead: `m x` gives back `b`, and `m` times its inverse is the
  identity matrix.

**`SharedCasesTest.kt`**: every `testdata/*.json` survey, with the same
checks as `test_shared_cases.py`. This is the test that keeps the two
implementations together.

- It finds `testdata/` through a *system property* set in
  `core/build.gradle.kts`, and `inputs.dir(testdata)` there tells Gradle to
  rerun the tests when a case changes (otherwise Gradle would say "up to
  date" and skip them).
- It reads the JSON with **kotlinx.serialization**, JetBrains' JSON library,
  as a `testImplementation` dependency: only the tests use it, and it is not
  in the app. `Json.parseToJsonElement(text)` gives a tree much like
  Python's `json.loads`, and `case["options"]?.jsonObject` reads like
  `case.get("options")`.
- `@ParameterizedTest` with `@MethodSource("cases")` runs the test once per
  file, named after it; Python's `@pytest.fixture(params=CASES)`.

## How close is "agrees"?

The shared cases allow 1 cm. The actual differences, measured once:

| Case | Kotlin minus Python |
|---|---|
| all seven positions | 0.04 to 0.07 mm |
| fitted depths | 0.02 to 0.04 mm |
| fitted sound-speed factor | 2 × 10⁻⁹ |

Even these are not real differences: `testdata/` stores positions to 9
decimal places of a degree, about 0.1 mm, so rounding the *stored* answer
accounts for all of it.

Is the 1 cm check strict enough to catch a real mistake? Leaving out the
"sea surface drops below the flat frame" term in `releasePosition` (about 2 m
at 5 km) made 7 tests fail, among them three shared cases. A mistake large
enough to matter at sea cannot pass.

## Running

From `android/`:

```bash
./gradlew :core:test                                  # all core tests
./gradlew :core:test --tests '*SharedCasesTest*'      # only the shared cases
```

The report, with one line per case, is
`core/build/reports/tests/test/index.html`.

## Try it yourself

1. Open `solver.py` and `Solver.kt` side by side and follow `_refine` /
   `refine` line by line. Where does NumPy do in one line what Kotlin does in
   a loop?
2. In `testdata/synthetic_surrounded.json`, change the first
   `slant_range_km` by 0.001 (1 m) and run `./gradlew :core:test`. Gradle
   reruns the tests because the input changed; which tests fail, and why
   does `closeToTruth` still pass? Undo the change.
3. In `refine`, change the starting `damping` from `1e-3` to `1.0`. Do the
   tests still pass? Look at `fix.iterations` (add a `println`) to see what
   it costs.
