# 3. The prototype: `triangulation.py`

**File:** `python/src/releasefinder/triangulation.py` (about 130 lines).
This is the original method, imported from the earlier project. The app used
it until roadmap step 2; the new solver (chapter 5) replaces it, and this
module is kept for reference. It is worth
understanding because it shows the idea in its simplest form, and because its
weaknesses explain the design of the new solver.

## How it works, in four functions

### `great_circle_distance(lat1, lon1, lat2, lon2)`

The distance between two points along the Earth's surface, treating the
Earth as a perfect sphere of radius 6371.009 km. It uses the **haversine
formula**, which stays accurate for short distances, where the more obvious
formula with `acos` loses precision. Result in kilometres.

### `horizontal_distances(slant_ranges, depths)`

Converts each slant range to a horizontal distance with Pythagoras,
`h = sqrt(S² − d²)` (see chapter 1). If a depth is greater than its range, the
square root would be of a negative number, so it raises an error naming the
bad rows.

### `mean_squared_error(x, locations, distances)`

Given a trial position `x = [lat, lon]`, it computes the great-circle distance
from `x` to each ship, subtracts the "measured" horizontal distance, squares
the differences and averages them. A position that fits all ranges perfectly
scores 0; the worse the fit, the bigger the number. Units: km².

### `find_optimal_location(locations, distances)`

Hands `mean_squared_error` to SciPy's general-purpose minimiser
(`scipy.optimize.minimize` with the L-BFGS-B method), starting from the ship
position with the shortest range. The minimiser tries positions, follows the
downhill direction of the error, and returns the latitude and longitude where
the error is smallest.

That is the whole method: **define an error, let a library minimise it.** The
new solver keeps this idea (chapter 4 explains it in depth) but changes what
error is minimised, in which coordinates, and from where it starts.

## What is wrong with it

These are the "known weaknesses" in [`docs/roadmap.md`](../roadmap.md).

### 1. It fits horizontal distances instead of the measured ranges

The deck unit measures S. The prototype first turns S into h and then fits h.
That conversion is not harmless. If S is off by 1 m, how far off is h? From
h = √(S² − d²), the rate of change is

```math
\frac{dh}{dS} = \frac{S}{h}
```

When the ship is far away, S ≈ h and the ratio is about 1: no harm. When the
ship is close to overhead, h is small and the ratio is large: a 1 m error in
S becomes several metres of error in h.

![Error magnification against horizontal distance](figures/overhead_error.png)

In the example survey the ship was nearly overhead (horizontal distance about
0.4 × depth), so every range error is magnified by about 2.5. Worse, if noise
makes a range from overhead slightly *shorter* than the depth, the square root
fails and the row is rejected, even though a range from overhead is the best
possible measurement of depth.

The new solver avoids the conversion by predicting S itself and comparing it
with the measurement, so a range from overhead never breaks a square root.
The magnification itself, though, is geometry, not a flaw of one method: a
range from nearly overhead says little about the horizontal position however
it is used. The new solver reports this honestly in its error ellipse, and
the app advises steaming further out (chapter 9, "Survey guidance").

### 2. Depth is per row

Each row has its own depth, but there is only one release and it is at one
depth. The new solver takes one depth (and can solve for it, chapter 8).

### 3. It can settle on the wrong answer

Starting from the nearest ship works when the ships surround the release.
When they are in a line or all on one side, there can be two good answers,
one on each side of the ship track, and the minimiser finds whichever is
downhill from the start. Chapter 7 shows this.

### 4. No measure of quality

It reports a mean squared error in km², which is hard to interpret: 0.0002 km²
is good or bad? The new solver reports the misfit in metres, an error ellipse
and warnings.

### 5. It works in degrees

The minimiser moves latitude and longitude directly. A step of 0.001° is a
different distance east–west than north–south (except at the equator), and the
numbers jump at ±180°. It also uses a spherical Earth.

## How different are the answers?

On the example survey, the prototype and the new solver agree to about 5 m.
The survey surrounds the release, so the problem is well posed and both methods
find the same minimum. The differences show up in harder geometry, near the
poles or the antimeridian, and in how much you can trust the answer.

## Try it yourself

```python
from releasefinder.triangulation import horizontal_distances

print(horizontal_distances([4.750], [4.744]))  # a range from nearly overhead
try:
    horizontal_distances([4.740], [4.744])     # 4 m short: noise, ship overhead
except ValueError as err:
    print("rejected:", err)
```

A 6 m difference between range and depth becomes a 239 m horizontal distance.
A range 4 m *shorter* than the depth, quite possible with noise when the ship
is right overhead, is rejected outright.

Next: [4. Least squares, gently](04-least-squares.md)
