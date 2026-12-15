# 7. Geometry warnings

**Code:** `geometry_warnings()`, `GeometryWarning`, and the two-sided search in
`_first_estimates()` and `locate()` (all in `solver.py`).

How well the ranges locate the release depends less on the quality of the
ranges than on **where the ship was** when it took them. This chapter
explains the ways a survey layout can go wrong, how the solver detects them,
and where each warning threshold comes from.

## Why geometry matters

Think of the range circles from chapter 1. If two circles cross at a right
angle, a small error in either radius moves the crossing point only a little.
If they cross at a shallow angle, nearly touching, a small error slides the
crossing point a long way along them. Ships spread all round the release give
right-angle crossings; ships bunched on one side give shallow ones.

The error ellipse (chapter 6) already measures this: a long, thin ellipse
means a shallow crossing. The warnings turn it, and two other checks, into
plain advice.

## The mirror-image problem

Put three ships on a straight north–south line. Each range tells you the
distance from the release to that ship. But a point 3 km east of the line and
its reflection 3 km west are at *exactly the same distance from every ship on
the line*. The ranges cannot tell them apart.

![Cost landscape for ships in a line, and for a slightly bent line](figures/mirror.png)

On the left, a straight track: the cost landscape has **two identical
valleys**, one each side of the track. Both fit perfectly (RMS 0.0 m).

On the right, the track is bent by 300 m. Now the reflection is no longer an
exact match: the wrong side's best fit has an RMS of 160 m, so the data can
tell the sides apart.

Real tracks are somewhere in between, and with noise the wrong valley can
end up slightly lower. Least squares (chapter 4) finds the bottom of
whichever valley it starts in, which is why the prototype, starting at the
nearest ship, could settle on the wrong side.

**What the new solver does:** `_first_estimates` returns two starting
points, one each side of the ship track (a point and its mirror image across
the track's main axis). `locate` runs Levenberg–Marquardt from both and keeps
the one with the lower cost. If the other ended somewhere else (more than 1 m
away), it is kept as `fix.alternative`, so the warnings can compare the two.

## The warnings

`geometry_warnings(fix, range_sigma_m)` returns a list of `GeometryWarning`
records, each with a **code** and a **message**. The code (`"mirror"`,
`"one_sided"`, …) is fixed and meant for programs: the Android app can show
its own translated text for each code. The message is for people.

| Code | When it fires | What it means |
|---|---|---|
| `mirror` | The other side fits nearly as well (see below) | Cannot tell which side of the track the release is on |
| `no_spare` | Depth is fitted from exactly three ranges | The fit is always perfect, so a wrong range cannot show. See chapter 8 |
| `depth_poor` | A fitted depth is uncertain by more than 2% (95%) | See chapter 8 |
| `sound_speed_poor` | A fitted sound-speed factor is uncertain by more than ±1% (95%) | See chapter 8 |
| `elongated` | The error ellipse is more than 3× longer than it is wide | Position much less certain in one direction |
| `one_sided` | All ships are within one half-circle around the release | All ranges from one side |

They are listed in order of how much they matter: a `mirror` warning means the
position may be wrong by kilometres. `no_spare` says nothing has checked the
ranges, so a mistyped one could go unnoticed. The others mean tens of metres.

### `mirror`: how much worse is "nearly as well"?

Compare the two fits by how much worse the other side's sum of squared
residuals is, measured in units of σ²:

```math
\Delta = \frac{\text{SSR}_\text{other} - \text{SSR}_\text{best}}{\sigma^2}
```

If Δ is large, the other side clearly fits worse. If it is small, noise could
have made the wrong side look better. How likely is that? A short
calculation (in the comment above `MIRROR_MIN_DELTA` in the code) shows that
the random part of Δ has a standard deviation of about 2√Δ. So the wrong side
"wins" if the noise pushes Δ down by more than √Δ / 2 standard deviations. For
a bell curve, the chance of that is

```math
P(\text{wrong side}) \approx \Phi\!\left(-\tfrac{\sqrt{\Delta}}{2}\right)
```

where Φ(x) is the chance that a standard bell-curve value falls below x.
Setting that chance to 1% gives √Δ / 2 = 2.33, so **Δ = 21.6**. Below that
the solver warns.

This was checked by simulation: 500 tracks bent by 5–50 m, with 5 m noise.

| Track bend | Wrong side chosen | Surveys with no warning | Wrong side among those |
|---|---|---|---|
| 5 m | 32% | 0 | 0 |
| 10 m | 19% | 0 | 0 |
| 20 m | 3% | 34 | 0 |
| 30 m | 0% | 226 | 0 |
| 50 m | 0% | 300 | 0 |

Whenever there was no warning, the solver had chosen the right side; and
every wrong choice was warned about.

### `elongated`: the ellipse is long and thin

The ratio of the ellipse's long and short axes does not depend on σ, only
on geometry. Ships spread over 60° of bearing give a ratio of 2.2; over 30°,
4.6; over 10°, 14. The threshold 3 catches the narrow spreads. The message
gives the bearing of the long axis, which is the direction a new range would
help least. You want a range from roughly at right angles to it.

### `one_sided`: is there a gap of more than 180°?

`station_bearings_deg` holds the direction from the release to each ship.
Sort the bearings and look at the gaps between neighbours, *including the
gap across north* (from the last bearing round to the first):

```python
bearings = sorted(fix.station_bearings_deg)
following = bearings[1:] + bearings[:1]          # each bearing's neighbour, wrapping round
gaps = [(b - a) % 360 for a, b in zip(bearings, following, strict=True)]
```

`% 360` turns the wrap-around gap (for example from 300° to 10°) into the
right positive number (70°). If any gap is more than 180°, there is a
half-circle with no ship in it: every ship is on one side.

This is the simplest and most intuitive check for someone on deck, and it is
a warning even when the ellipse looks fine, because one-sided surveys are also
the most sensitive to depth and sound-speed errors (chapter 8).

## Try it yourself

Three ships on a straight north–south track, 3 km east of a release 4000 m
down:

```python
import math
from releasefinder.geodesy import LocalFrame, geodetic_to_ecef
from releasefinder.solver import geometry_warnings, locate

frame = LocalFrame(30.0, 20.0)                     # the true release is here
release = geodetic_to_ecef(30.0, 20.0, -4000.0)    # 4000 m down
lats, lons, ranges = [], [], []
for north in (-4000, 0, 4000):
    lat, lon, _ = frame.to_geographic(3000, north)  # 3 km east of the release
    lats.append(lat)
    lons.append(lon)
    ranges.append(math.dist(geodetic_to_ecef(lat, lon), release))

fix = locate(lats, lons, ranges, depth_m=4000)
for w in geometry_warnings(fix, range_sigma_m=5.0):
    print(w.code, "-", w.message)
```

Change `3000` in `to_geographic(3000, north)` to `3000 + 0.02 * north` (a
slanted but still straight track) and then to `3000 + 300 * (north / 4000) ** 2`
(a bent track), and watch the `mirror` warning come and go.

Next: [8. Fitting depth and sound speed](08-depth-and-sound-speed.md)
