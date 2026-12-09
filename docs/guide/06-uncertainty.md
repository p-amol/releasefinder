# 6. How sure are we? Uncertainty and the error ellipse

**Code:** `Fix.covariance`, `Fix.error_ellipse()`, `_inverse_spd()` and
`_symmetric_2x2_eigen()` in `solver.py`.

A position alone does not tell you whether to trust it to 5 m or to 500 m.
This chapter explains how the solver turns "each range is off by a few metres"
into "the release is inside this ellipse, 95% of the time".

## Two kinds of error

- **Random errors** differ from ping to ping: timing jitter, the ship moving
  during the ping, GPS noise. Some ranges come out a bit long, some a bit
  short. We describe their size by a **standard deviation σ** ("sigma"), the
  typical size of one range's error. You choose σ from experience with your
  equipment (a few metres is common); the solver cannot know it.
- **Systematic errors** push every range the same way: a wrong depth, a wrong
  sound speed, the GPS antenna being 30 m from the transducer. They do not
  average out.

Everything in this chapter is about **random** errors. Systematic errors are
discussed at the end.

## How a range error moves the answer

Chapter 4 showed that a small change in the residuals moves the best position
by the Gauss–Newton step:

```math
\Delta p = (J^\mathsf{T} J)^{-1} J^\mathsf{T}\, \delta S
```

Read it as: "if the ranges change by δS, the answer moves by Δp". The matrix
(JᵀJ)⁻¹Jᵀ is fixed by the geometry, meaning where the ships were relative to
the release. Good geometry makes it small: range errors barely move the
answer. Bad geometry makes it large in some direction.

## Covariance: the spread of the answer, as a table

If each range has random error σ, independent of the others, then from the
formula above the answer's spread is described by the **covariance matrix**

```math
C = \sigma^2\, (J^\mathsf{T} J)^{-1}
```

For two unknowns, C is a 2×2 table:

```
| variance of east           how east and north errors move together |
| (same, mirrored)           variance of north                        |
```

- The **variance** is the square of the standard deviation. √C₁₁ is the
  standard deviation of the east position, √C₂₂ that of north.
- The off-diagonal **covariance** says whether an error east tends to come
  with an error north (positive), south (negative), or neither (zero).

`Fix.covariance` stores (JᵀJ)⁻¹, the part that depends only on geometry, and
you multiply by σ² for your σ. For the example survey:

```
(JᵀJ)⁻¹ = |  6.71  −0.18 |
          | −0.18   3.28 |
```

So with σ = 1 m, the east position is uncertain by √6.71 = 2.6 m and north
by √3.28 = 1.8 m, and the two are nearly unrelated. North is better determined
here because the directions from the ships to the release have larger
north–south components than east–west ones: look at the Jacobian table in
chapter 4, where the north column has the bigger numbers.

## The error ellipse

Uncertainty in two directions at once is best drawn as an ellipse. The ellipse
is the region that contains the true position with a chosen probability
(95% by default). `Fix.error_ellipse(range_sigma_m)` computes it in three steps.

1. **Directions.** An ellipse has a long axis and a short axis. They point
   along the **eigenvectors** of C: the directions in which the spread is
   largest and smallest, with no correlation between them. The amount of
   spread along each is the matching **eigenvalue**. For a 2×2 table there
   is a short exact formula, which is `_symmetric_2x2_eigen`:

   ```python
   mean = (a + c) / 2
   spread = math.hypot((a - c) / 2, b)
   return mean + spread, max(mean - spread, 0.0), math.atan2(2 * b, a - c) / 2
   ```

   (the larger eigenvalue, the smaller one, and the angle of the long axis).

2. **Size.** The semi-axes are k × √(eigenvalue). The factor k sets the
   probability. In one dimension you may know "±1.96 σ covers 95%". In two
   dimensions the point must be inside in *both* directions at once, so the
   factor is larger. The probability of being within k standard
   deviations in 2-D is 1 − e^(−k²/2) (this follows from the chi-squared
   distribution with two degrees of freedom), so

   ```math
   k = \sqrt{-2 \ln(1 - 0.95)} = 2.45
   ```

3. **Orientation.** The angle is converted to an **azimuth**: degrees
   clockwise from north, as on a chart. An axis has no front or back, so it is
   given between 0° and 180°.

For the example survey with σ = 5 m the 95% ellipse has semi-axes of 32 m and
22 m, with the long axis at azimuth 93° (almost east–west). That is about
63 m × 44 m in full. The release is very probably within a few tens of metres
of the fix, so the 360 m offset from the anchor drop is real movement during
the fall, not solver error.

## Checking it against known truth

A formula like this is easy to get subtly wrong, so the tests check it by
**simulation** (the Monte Carlo method): invent a release position, compute
the exact ranges, add random noise of σ = 5 m, solve, and repeat hundreds of
times. If the ellipse is right, about 95% of the solutions land inside it.

![Simulated fixes and their 95% ellipses for two survey layouts](figures/ellipse.png)

On the left, ships all round: a small, round ellipse. On the right, all three
ships to the east: the ellipse is stretched north–south, because ships to the
east pin down east–west distances well but north–south poorly. In both
cases about 95% of the simulated fixes fall inside, which is the check.

## What the ellipse does **not** include

- **Systematic errors.** A wrong depth or sound speed shifts the answer
  without widening the ellipse. In the example survey, the residuals all have
  the same sign (chapter 5), a hint of exactly this kind of error.
- **Your choice of σ.** The ellipse scales with σ. If you say 5 m and the
  truth is 20 m, the ellipse is four times too small. For the example, σ = 20 m
  gives 127 × 88 m semi-axes.

## RMS misfit versus σ

`Fix.rms_m` is the *observed* misfit; σ is the *assumed* error per range. With
many ranges, rms is a decent estimate of σ. With three ranges and two unknowns
there is only one "spare" measurement, so the rms is a rough guide at best.
That is why `error_ellipse` asks you for σ instead of using the rms.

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
print(fix.covariance.round(2))
for sigma in (2, 5, 20):
    e = fix.error_ellipse(sigma)
    print(f"sigma {sigma:2} m: {e.semi_major_m:5.1f} x {e.semi_minor_m:5.1f} m, "
          f"long axis at {e.azimuth_deg:.0f} deg")
```

Next: [7. Geometry warnings](07-geometry-warnings.md)
