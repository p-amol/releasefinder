# 4. Least squares, gently

This chapter has no code of its own. It explains the idea that both solvers
use, so that chapter 5 reads easily. Take it slowly. Everything later builds
on the four ideas here: **residual, cost, Jacobian, step**.

## Residuals

Suppose we guess that the release is at position **p** (east, north). For
each ship i we can *predict* the slant range, ρᵢ(p), the straight-line
distance from the ship to p at the given depth. The **residual** is how far
the measurement is from the prediction:

```math
r_i = S_i - \rho_i(p)
```

If the guess were perfect and the measurements had no errors, every residual
would be 0. In practice they are a few metres, positive or negative.

## The cost: one number for "how bad is this guess"

We combine the residuals into a single number, the **cost**:

```math
\text{cost}(p) = \sum_i r_i^2
```

Why squares?

- Squaring makes every term positive, so errors cannot cancel out.
- It punishes one big error more than several small ones.
- It is smooth, so we can use slopes (derivatives) to find the bottom.
- If the measurement errors are random and bell-shaped (Gaussian), the
  position with the smallest sum of squares is also the *most likely*
  position. That is the statistical reason it is the standard choice.

The best position is the one with the lowest cost. This is the **method of
least squares**.

## The landscape

Picture the cost as a landscape: for every possible position on the map, a
height. The answer is the lowest point. Here is that landscape for the
example survey, drawn as contour lines (lines of equal cost), like a map of
a valley:

![Contours of the cost for the example survey, with the solver's path](figures/cost_landscape.png)

The bottom of the bowl is the fix. The blue line shows the solver walking
down from a poor start at one of the ships. The rest of this chapter explains
how it chooses each step.

## The Jacobian: slopes

To walk downhill, we need to know which way is down. That depends on how each
predicted range changes when we move the guess. These rates of change are
collected in a table called the **Jacobian**, **J**:

- one **row** per ship (per range),
- one **column** per unknown (east, north, …),
- each entry: "if I move the guess 1 m in this direction, how many metres
  does this ship's predicted range grow?"

There is a nice geometric meaning. Moving the release directly *away* from a
ship lengthens that ship's range by 1 m per metre moved. Moving it sideways
does not change it at all (to first order). In between, the change is the
**cosine of the angle** between the move and the ship-to-release direction.
So each row of J is simply the unit vector pointing from the ship to the
release. For example, a ship due west of the release, at the same depth, has
the row (1, 0): moving east lengthens its range metre for metre, moving north
does nothing.

In the example survey, at the fix:

| Ship | ∂ρ/∂east | ∂ρ/∂north |
|---|---|---|
| 1 | −0.29 | 0.26 |
| 2 | 0.26 | 0.32 |
| 3 | 0.00 | −0.36 |

The numbers are small (well below 1) because the ranges are mostly
*vertical*: the release is 4.7 km down and only about 2 km across, so moving it
sideways changes the slant range only a little.

## Gauss–Newton: replace the curve by a straight line, then solve

Near the current guess p, each predicted range changes almost linearly with a
small step Δ:

```math
\rho_i(p + \Delta) \approx \rho_i(p) + J_i \, \Delta
```

So after the step, the residuals are approximately r − JΔ. We choose the step Δ
that makes these new residuals as small as possible in the least-squares
sense. Because everything is now linear, this has an exact answer, from the
**normal equations**:

```math
(J^\mathsf{T} J)\, \Delta = J^\mathsf{T} r
```

Where does that come from? The cost after the step is Σ(rᵢ − JᵢΔ)². At its
minimum, its slope with respect to Δ is zero. Setting that derivative to zero
gives exactly this equation. JᵀJ is a small square table (2×2 for two
unknowns) and Jᵀr is a short list, so solving it is cheap.

Then take the step, recompute the residuals and J at the new position, and
repeat. This is the **Gauss–Newton method**. Near the answer it is very fast:
each step roughly doubles the number of correct digits.

Here is the actual sequence from the figure above (start at ship 3, about
1.85 km from the answer):

| Iteration | East (m) | North (m) | Cost (m²) |
|---|---|---|---|
| 0 (start) | −42 | 2247 | 1 458 556 |
| 1 | −107 | 790 | 51 960 |
| 2 | −37.5 | 405.4 | 496.5 |
| 3 | −35.2 | 396.6 | 473.055 |
| 4 | −35.3 | 396.8 | 473.044 |

The cost drops a thousandfold and then settles: 473 m² is the smallest
possible, because the three measured ranges do not quite agree with each other
(chapter 6 comes back to that).

## Levenberg–Marquardt: a careful Gauss–Newton

The straight-line approximation is only good *near* the current guess. Far
away it can suggest a step that overshoots and makes things worse. The
**Levenberg–Marquardt** (LM) method adds a safety brake, the *damping* λ:

```math
(J^\mathsf{T} J + \lambda \,\mathrm{diag}(J^\mathsf{T} J))\, \Delta = J^\mathsf{T} r
```

- With λ tiny, this is the plain Gauss–Newton step: bold.
- With λ large, the extra term dominates, and the step becomes short and
  points straight downhill: cautious.

After each trial step:

- if the cost went **down**, accept the step and divide λ by 10 (trust the
  straight-line model more);
- if the cost went **up**, reject the step, stay put, and multiply λ by 10
  (take a shorter step next time).

This simple rule makes the method both fast near the answer and safe far
from it. It stops when the proposed step is shorter than 0.1 mm: we are at
the bottom.

## One thing least squares cannot do

LM walks downhill from wherever it starts. If the landscape has **two**
valleys, it finds the bottom of the one it starts in, which is not
necessarily the deepest. A good starting point therefore matters. The new
solver computes one without any guess (chapter 5), and for difficult
geometry it starts from two places and compares (chapter 7).

## Try it yourself

```python
import numpy as np
from releasefinder import solver

ships = np.array([[-3000.0, 0, 0], [3000.0, 0, 0], [0, 3000.0, 0]])  # metres
true = (200.0, 100.0)
depth = 4000.0
ranges, _ = solver._predicted_ranges(ships, *true, depth, 1.0)  # perfect ranges

start = np.array([0.0, 0.0, depth, 1.0])  # east, north, depth, sound-speed factor
for k in range(5):
    s = solver._refine(ships, ranges, start, [0, 1], k, 1e-4)
    print(k, np.round(s.p[:2], 3), f"cost {s.cost:.2e}")
```

The underscore in `_refine` and `_predicted_ranges` marks them as internal
helpers. You would not normally call them, but they are handy for watching
the method work. Each line runs the method for k steps from the same start;
the cost falls towards zero and the position reaches (200, 100).

Next: [5. The new solver, function by function](05-the-solver.md)
