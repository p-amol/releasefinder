# 13. Kotlin for Python readers: the geodesy port

The first real Kotlin code is a port of `geodesy.py` (chapter 2) to
`android/core/src/main/kotlin/io/github/pamol/releasefinder/core/Geodesy.kt`,
with its tests in `android/core/src/test/kotlin/.../GeodesyTest.kt`. The maths
is the same, line by line; this chapter explains the Kotlin, side by side with
the Python you know.

## A module without Android: `core`

The project now has two modules (chapter 12):

| Module | Contains | Plugin | Tests run on |
|---|---|---|---|
| `app` | screens, Android code | `com.android.application` | (none yet) |
| `core` | the maths: geodesy, later the solver | `org.jetbrains.kotlin.jvm` | the computer, in seconds |

`core` is plain Kotlin for the JVM (Java virtual machine). It cannot use any
Android class, which is the point: the solver cannot accidentally depend on
the phone, and its tests need no emulator. `app` uses it through one line in
`app/build.gradle.kts`, `implementation(project(":core"))`, much as `app.py`
imports `solver.py`. Android converts the JVM code to its own format when it
packages the app.

## Kotlin, side by side with Python

### Values and variables

```python
phi = math.radians(lat)          # Python: any name can be reassigned
```
```kotlin
val phi = Math.toRadians(lat)    // val: can never be reassigned
var h = 0.0                      // var: can be
```

Use `val` unless the value really changes (in `ecefToGeodetic`, `phi` and `h`
change on each pass of the loop, so they are `var`). Reading code is easier
when most names mean one thing for their whole life.

### Types

Kotlin checks types when compiling, not when running:

```kotlin
fun geodeticToEcef(lat: Double, lon: Double, h: Double = 0.0): Ecef
```

This is Python's `def geodetic_to_ecef(lat: float, lon: float, h: float = 0.0)`
with the hints made compulsory: passing a `String` is a compile error, not a
crash at sea. `Double` is Python's `float` (both are 64-bit IEEE 754 numbers, so
the same formula gives the same result to the last few digits). Inside a
function the type is usually worked out for you: `val n = WGS84_A / sqrt(…)`
is a `Double` without saying so.

`h: Double = 0.0` is a default argument, as in Python. Arguments can be named
at the call too: `frame.toLocal(45.0, 10.0, h = -100.0)`.

### Constants

```kotlin
const val WGS84_A = 6378137.0
const val WGS84_F = 1.0 / 298.257223563
```

`const val` is a value fixed when compiling. Note `1.0 /`, not `1 /`: in
Kotlin, as in C and Java, `1 / 298` divides two whole numbers and gives 0.
(Here Kotlin would have converted `1` because the other side is a `Double`,
but writing `1.0` says what is meant.)

### Tuples become data classes

Python returns a tuple, `return x, y, z`. Kotlin has no tuples of that kind;
the port uses small **data classes**:

```kotlin
data class Ecef(val x: Double, val y: Double, val z: Double)
```

A data class is Python's `@dataclass(frozen=True)`: it holds values, prints
itself readably, and compares by value. It also unpacks like a tuple:

```kotlin
val (x0, y0, z0) = geodeticToEcef(lat0, lon0)    // Python: x0, y0, z0 = ...
```

Named classes also help the reader: `Ecef`, `Geodetic` and `Enu` say which
coordinates a triple of numbers is in, and `toLocal(...).north` reads better
than `[1]`.

### Loops and lambdas

```python
for _ in range(5):
    ...
```
```kotlin
repeat(5) {
    ...
}
```

The braces `{ ... }` are a **lambda**, a function without a name; `repeat`
calls it 5 times. Lambdas take arguments before `->`:

```kotlin
rotation().map { r -> r[0] * d[0] + r[1] * d[1] + r[2] * d[2] }
```

is Python's `[r[0]*d[0] + r[1]*d[1] + r[2]*d[2] for r in rotation()]`.
`(0..2).map { i -> … }` is `[… for i in range(3)]`: `0..2` includes both ends.

### `if` gives a value

```kotlin
h = if (abs(sinPhi) < 0.9) {
    p / cos(phi) - n
} else {
    z / sinPhi - n * (1 - WGS84_E2)
}
```

In Kotlin `if` is an expression, like Python's `a if cond else b`, but it can
hold whole blocks.

### Class methods: `companion object`

`LocalFrame.centred_on(lats, lons)` is a `@classmethod` in Python. Kotlin puts
such functions in a `companion object` inside the class; the call looks the
same, `LocalFrame.centredOn(lats, lons)`.

Python raises `ZeroDivisionError` when given no positions. Kotlin would
quietly return `NaN` (dividing a `Double` by zero is not an error), so the
port checks first:

```kotlin
require(lats.isNotEmpty() && lats.size == lons.size) { "need one or more positions, …" }
```

`require` throws `IllegalArgumentException` with the message when the
condition is false: Python's `if not …: raise ValueError(…)`.

## The trap: `%` is not Python's `%`

This is the one line that does **not** translate literally. Python and Kotlin
disagree about the remainder of a negative number:

| | Python | Kotlin |
|---|---|---|
| `-190 % 360` | `170` | `-190` |
| `(-190.0).mod(360.0)` | | `170.0` |

Python's `%` takes the sign of the right side (always 0 to 360 here); Kotlin's
`%` takes the sign of the left side, like C and Java. Kotlin's `mod()` behaves
like Python's `%`. So

```python
lon0 = (ref + offset + 180) % 360 - 180
```

becomes

```kotlin
private fun wrap180(degrees: Double): Double = (degrees + 180).mod(360.0) - 180
```

With `%`, ships at 179.9° and −179.9° get a centre at 0°, on the far side of
the Earth. This was checked: replacing `mod` with `%` makes the test
`centreStraddlingTheAntimeridian` fail. Every `%` in the solver port needs the
same care.

## The tests: JUnit

The tests use **JUnit**, the standard Java/Kotlin test framework, in its
current version (6). They are ports of `test_geodesy.py`, one test per Python
test, with the same names in camelCase.

| pytest | JUnit |
|---|---|
| a function named `test_…` | a method marked `@Test` in a class |
| `assert x == pytest.approx(y, abs=1e-6)` | `assertEquals(y, x, 1e-6)` (expected first) |
| `@pytest.mark.parametrize("lat0", [0.0, 45.0])` | `@ParameterizedTest` with `@ValueSource(doubles = [0.0, 45.0])` |
| `random.Random(1)` | `kotlin.random.Random(1)` (a different sequence, same idea) |

One Python test uses `pyproj`, an independent geodesy library, to compute the
exact distance along the ellipsoid (the geodesic) between random points, and
checks that the straight-line distance in the local frame agrees within 2 mm.
Kotlin has no `pyproj`, so twelve such distances were computed once with
`pyproj` and written into `distancesMatchGeodesic` as fixed numbers. The
Kotlin code is then checked against the same independent truth as the
Python code, not merely against the Python code.

### Running them

From `android/`:

```bash
./gradlew :core:test        # only the core module's tests (a few seconds)
./gradlew build             # build everything, run all tests and Android Lint
```

`:core:test` means "the `test` task of the module `core`". Passing tests print
nothing; the results are in `core/build/reports/tests/test/index.html` (open
it in a browser). In Android Studio, the green arrow next to a test runs it.

## Will Kotlin and Python give the same numbers?

Very nearly, but not to the last digit, and the tests should not demand it.
The same formula in the same order gives the same `Double`, but:

- library functions such as `sin`, `atan2` and `hypot` may differ in the last
  bit between Python (C library) and Java;
- Python 3.12 and later add up floats in `sum()` with extra precision
  (compensated summation); Kotlin's `sum()` adds them plainly;
- iterations (as in `ecefToGeodetic`, and in the solver) can amplify such
  differences slightly.

These are differences around 1e-15 relative, far below a millimetre. That is
why the shared `testdata/` cases (next step) compare with tolerances, never
exactly.

## Try it yourself

1. Run `./gradlew :core:test` and open `core/build/reports/tests/test/index.html`.
2. Break the code: in `Geodesy.kt`, change `repeat(5)` to `repeat(1)` in
   `ecefToGeodetic`. Which tests fail, and why? (Chapter 2: each pass gains
   several digits.) Undo it.
3. In Android Studio, open `GeodesyTest.kt` and run one test with the green
   arrow in the margin.
4. Compare `geodesy.py` and `Geodesy.kt` side by side (in Studio: right-click
   a tab → Split Right). Find the line where the translation is not literal.
