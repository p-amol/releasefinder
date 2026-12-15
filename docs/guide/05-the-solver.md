# 5. The new solver, function by function

**File:** `python/src/releasefinder/solver.py`. Read chapter 4 first.

The file is long, but it is built from small pieces. This chapter follows
the order in which `locate()` runs them:

```mermaid
flowchart TD
    A["locate(lats, lons, ranges, depth)"] --> B[check inputs,<br/>decide which unknowns are free]
    B --> C[LocalFrame.centred_on:<br/>ships to metres]
    C --> D["_first_estimates:<br/>two starting points,<br/>one each side of the ship track"]
    D --> E1["_refine from start 1<br/>(Levenberg–Marquardt)"]
    D --> E2["_refine from start 2"]
    E1 --> F[keep the lower cost]
    E2 --> F
    F --> G["to_fix: back to lat/lon,<br/>covariance, bearings"]
    G --> H[Fix]
```

## 1. The unknowns: `PARAMETERS` and `free`

```python
PARAMETERS = ("east", "north", "depth", "sound_speed")
```

Inside the solver the guess is always a list of four numbers,
`p = [east, north, depth, k]`. East and north are always solved for. Depth and
the sound-speed factor k are solved for only if asked (chapter 8); otherwise
they stay at their given values (the depth you passed in, and k = 1). The list
`free` holds the positions of the unknowns being solved for:

```python
free = [0, 1] + [2] * fit_depth + [3] * fit_sound_speed
```

`[2] * True` is `[2]` and `[2] * False` is `[]`, a compact Python idiom. So
`free` is `[0, 1]` normally, `[0, 1, 2]` when fitting depth, and so on.

**Why at least one range more than unknowns?** With exactly as many ranges as
unknowns, the solver can usually fit them all *perfectly*, whatever the
errors, and there is nothing left over to show whether the answer is any good.
One extra range lets the misfit reveal inconsistency. That is why
`ranges_needed()` normally asks for one more than the unknowns (and never less
than 3). Fitting depth alone is the one exception, with three ranges for three
unknowns: chapter 8 explains why, and what the app warns about.

## 2. Into metres

```python
frame = LocalFrame.centred_on(lats, lons)
ships = np.array(
    [frame.to_local(lat, lon) for lat, lon in zip(lats, lons, strict=True)]
)
```

Every ship becomes `(east, north, up)` in metres from the middle of the
survey (chapter 2). From here on the solver never touches degrees.

## 3. The predicted range and its slopes: `_release_position`, `_predicted_ranges`

`_release_position(east, north, depth)` turns the guess into a 3-D point:

```python
drop = (east**2 + north**2) / (2 * WGS84_A)
return np.array([east, north, -drop - depth_m])
```

The `drop` is the curvature correction from chapter 2: the sea surface is
lower than the flat frame by d²/(2R), and the release is `depth` below the
*sea surface*, not below the flat plane.

`_predicted_ranges(ships, east, north, depth, scale)` returns two things:

1. **The predicted ranges**: `scale × |release − ship|` for each ship.
   `scale` is the sound-speed factor k (chapter 8): normally 1.
2. **The Jacobian**, with four columns: how each predicted range changes per
   unit change of east, north, depth and k.

From chapter 4, the east and north columns are the components of the unit
vector from ship to release: `diff[:, :2] / rho`. There is one small extra
term, `diff[:, 2:3] * up_slope`, because moving the release east also moves
it *down* slightly (the curvature drop grows with distance). The comment in
the code explains why even this tiny term matters: if the slopes are slightly
wrong, the solver's idea of "the bottom" disagrees with the true bottom, and it
keeps proposing tiny steps that never help.

The depth column is `−diff_z / rho`: making the release deeper moves it
straight down, and that lengthens each range by the vertical share of its
direction. The k column is just `rho`: increasing k by 0.01 lengthens every
predicted range by 1% of itself.

## 4. A starting point without guessing: `_first_estimates`

LM needs a start (chapter 4). The prototype started at the nearest ship; the
new solver *calculates* a start directly from the data. The trick is to turn
the curved equations into straight ones.

**The trick.** For each ship, the measured range should equal the distance:

```math
|s_i - r|^2 = S_i^2
```

where sᵢ is the ship's position and r the release's. Expand the left side:

```math
|s_i|^2 - 2\, s_i \cdot r + |r|^2 = S_i^2
```

The awkward term is |r|², which is quadratic in the unknown r and includes
the unknown depth. But it is **the same for every ship**. So subtract the
average of all these equations from each one, and it cancels:

```math
2\,(s_i - \bar{s}) \cdot r = (|s_i|^2 - \overline{|s|^2}) - (S_i^2 - \overline{S^2})
```

(a bar means "average over the ships"). This is **linear** in r: one
straight-line equation per ship, in the two unknowns east and north. The
ships are all at the surface, so the vertical part of sᵢ − s̄ is about
zero and the depth drops out entirely. Solve these linear equations by least
squares (`np.linalg.lstsq`) and you have a start with no guessing at all.

In the example survey this start is 9.8 m from the final answer. It is not
exact because the three ranges disagree slightly with each other, and the
straight-line version weighs those disagreements differently.

**When the ships are in a line.** If the ships lie on a straight track, the
linear equations only pin down the position *along* the track: from a line
of ships you cannot tell which side of the line the release is on. Solving
them anyway turns rounding errors into nonsense. (Before this was fixed, a
straight track gave an answer 18,500 km away.) So the function first measures
the shape of the ship layout:

- `_station_axes` finds the direction in which the ships are most spread out
  (`along`) and the direction at right angles (`across`), and how spread out
  they are in each. These are the **principal axes** of the points.
  Technically they are the eigenvectors of the 2×2 table of spreads, which
  `_symmetric_2x2_eigen` computes with a closed formula.
- If the across-spread is less than 5% of the along-spread (`LINE_RATIO`), the
  ships count as "in a line". Then the function solves the same differencing
  trick in one dimension for the along-track position α. It gets the distance
  from the track, β, from the ranges and depth: by Pythagoras,
  `(tᵢ − α)² + β² + depth² = Sᵢ²`, where tᵢ is ship i's position along the track.

**Two starts.** Either way, the function returns the start *and its mirror
image* across the ship track: `p - 2 * offset * across`. Chapter 7 explains
why. In the example (ships surrounding the release) both starts lead to the
same answer.

## 5. Walking downhill: `_refine`

This is the Levenberg–Marquardt method from chapter 4, line for line:

```python
jtj = jac.T @ jac
step = _solve_spd(jtj + damping * np.diag(np.diag(jtj)), jac.T @ residuals)
if step is None:
    break                                   # no information in some direction
if np.linalg.norm(step * metres_per_unit) < tolerance_m:
    converged = True                        # the step is negligible: at the bottom
    break
trial = misfit(p + full(step))
if trial[2] < cost:                         # better: accept, be bolder
    p = p + full(step)
    residuals, jac, cost = trial
    damping = max(damping / 10, 1e-12)
else:                                       # worse: reject, be more careful
    damping *= 10
```

Some details:

- `misfit(p)` computes the residuals, the Jacobian **restricted to the free
  columns** (`jac[:, free]`), and the cost.
- `full(step)` puts the step for the free unknowns back into a four-number
  vector, with zeros for the fixed ones.
- `metres_per_unit` converts the step to metres so "negligible" means the same
  thing for every unknown: a change of 0.0001 in k changes a 5 km range by
  0.5 m, which is not negligible, although 0.0001 is a small number.
- The check for a negligible step comes **before** trying it. At the bottom,
  rounding makes tiny steps look "not better"; rejecting them would only
  inflate the damping for no gain.

### Solving the small linear system: `_cholesky`, `_solve_spd`

Each step needs to solve (JᵀJ + damping) Δ = Jᵀr: a 2×2, 3×3 or 4×4 system.
NumPy could do it, but the code does it by hand so the Kotlin app can copy it
line by line with no maths library.

The method is the **Cholesky decomposition**. JᵀJ is symmetric and "positive
definite" (it comes from squares, so it behaves like a positive number). Any
such matrix can be written as **L Lᵀ**, where L is lower-triangular (zeros
above the diagonal). Solving with a triangular matrix is easy: the first row
has one unknown, the second row two of which one is already known, and so on.

A small example by hand. Take

```
m = | 4  2 |      b = | 8 |
    | 2  5 |          | 9 |
```

1. **Factor.** L₁₁ = √4 = 2. L₂₁ = 2 / L₁₁ = 1. L₂₂ = √(5 − L₂₁²) = √4 = 2.
   So L = [[2, 0], [1, 2]], and indeed L Lᵀ = [[4, 2], [2, 5]].
2. **Solve L y = b top-down:** y₁ = 8/2 = 4; y₂ = (9 − 1·4)/2 = 2.5.
3. **Solve Lᵀ x = y bottom-up:** x₂ = 2.5/2 = 1.25; x₁ = (4 − 1·1.25)/2 = 1.375.

Check: 4·1.375 + 2·1.25 = 8 ✓ and 2·1.375 + 5·1.25 = 9 ✓.

If a number under a square root (a *pivot*) comes out zero or negative, the
matrix has no information in some direction: for example, ships in a line
cannot fix depth. `_cholesky` returns `None` then, and the caller handles it.
`_inverse_spd` uses the same solver to build the inverse matrix, which
chapter 6 needs.

## 6. Choosing and packaging the answer: back in `locate`

```python
# simplified: the arguments are left out
best, other = sorted((_refine(...) for start in _first_estimates(...)), key=lambda s: s.cost)
```

Run LM from both starts and sort by cost: `best` has the lower cost. If the two
ended more than 1 m apart (`SAME_MINIMUM_M`), they found genuinely different
minima, and `other` is kept as `Fix.alternative`.

`to_fix` converts the answer back to latitude/longitude with
`frame.to_geographic` and fills in the `Fix`:

| Field | Meaning |
|---|---|
| `lat`, `lon`, `depth_m` | The release position |
| `residuals_m` | Measured minus predicted range, per ship, at the answer |
| `rms_m` | √(mean of residuals²): the typical misfit, in metres |
| `iterations`, `converged` | How LM ended |
| `covariance` | (JᵀJ)⁻¹, the raw material for uncertainty (chapter 6) |
| `station_bearings_deg` | Direction from the release to each ship, clockwise from north |
| `alternative` | The other side's answer, if different (chapter 7) |
| `parameters`, `sound_speed_factor` | Which unknowns were fitted, and k (chapter 8) |

`Fix` is a **frozen dataclass**: a simple record whose fields cannot be
changed after it is made. That prevents accidental edits to a result.

## Reading the example's answer

```
rms 12.6 m      residuals  −9.7  −10.5  −16.4 m
```

All three residuals are **negative**: every measured range is shorter than
the model predicts. Random errors would usually give mixed signs. A common
sign hints at a systematic cause, such as a depth that is slightly too large
or a sound speed that is slightly off, which shortens or lengthens every range
together. With only three ranges for two unknowns the solver cannot tell
these apart, but chapter 8 shows how more ranges can.

## Try it yourself

```python
import json
from pathlib import Path
from releasefinder.solver import locate

case = json.loads(Path("../testdata/example_equator.json").read_text())
st = case["stations"]
fix = locate(
    [s["lat"] for s in st],
    [s["lon"] for s in st],
    [s["slant_range_km"] * 1000 for s in st],
    depth_m=case["depth_km"] * 1000,
)
print(f"{fix.lat:.6f}, {fix.lon:.6f}  depth {fix.depth_m:.0f} m")
print("residuals (m):", fix.residuals_m.round(1), " rms:", round(fix.rms_m, 1))
print("iterations:", fix.iterations, " converged:", fix.converged)
print("other minimum:", fix.alternative)
```

Next: [6. How sure are we?](06-uncertainty.md)
