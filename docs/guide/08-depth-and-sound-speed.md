# 8. Fitting depth and sound speed

**Code:** the `fit_depth` and `fit_sound_speed` options of `locate()`,
`Fix.depth_sigma_m()`, `Fix.sound_speed_sigma()`, and the `depth_poor` and
`sound_speed_poor` warnings (all in `solver.py`).

So far the depth was *given* and every range was taken at face value. Both are
assumptions, and both can be wrong by more than the random range errors. This
chapter explains when the solver can work them out from the ranges themselves,
and when it cannot.

## Depth

### Why fit it?

The depth you give is built from several numbers: water depth from the echo
sounder, minus the release's height above the seafloor, minus the transducer's
depth below the surface. Each has its own error, and the echo sounder itself
assumes a sound speed. A depth that is 1% off (47 m in the example) is not
unusual.

### How

With `fit_depth=True`, depth becomes a third unknown alongside east and north.
Nothing else changes: it gets its own Jacobian column (chapter 5), and the
depth you pass in is only the starting guess, and a rough one will do.

There is one trap. A release as far *above* the ships as it is really below
them would give almost the same ranges, because a range is only a distance.
From a guess of 1 or 2 m the fit could settle there and report a depth of
about −4000 m. `locate()` therefore turns a negative fitted depth over and
refines again from below the surface.

`fix.depth_sigma_m(σ)` gives the uncertainty of the fitted depth: the square
root of its diagonal entry in the covariance (chapter 6), times σ. Multiply by
1.96 for a 95% interval.

### When it works, and when it does not

How well the ranges determine depth depends on the layout (σ = 5 m, depth
4000 m, simulated):

| Layout | Depth ±1σ | Position ellipse compared with depth given |
|---|---|---|
| Ships all round, any radius | 2–7 m | the same |
| One side, spread over 135° | 12 m | 2.6× larger |
| One side, spread over 60° | 70 m | 6× larger, and warned |
| Ships in a straight line | cannot be found | warned |

Three ideas explain this table.

- **Ships all round: depth is almost free.** If the release were deeper, every
  range would get longer by about the same amount. That does not pull the
  position sideways in any direction, so depth and position do not interfere,
  and the position is as good as if depth had been given.
- **Ships on one side: depth and position trade off.** "A bit deeper" and "a
  bit further from the ships" both make all the ranges longer, so the data
  struggle to separate them, and the position becomes less certain. The
  error ellipse includes this automatically: it uses the east/north part of the
  covariance, which allows for every possible depth.
- **Ships in a line: impossible.** For ships on a line, the range depends only
  on (distance from the line)² + depth². You can make the release shallower
  and further from the line and fit the ranges equally well. The solver cannot
  converge (it slides along this valley), and the depth uncertainty comes out
  huge.

A range from **near overhead** is the single best measurement of depth,
because it is almost entirely vertical. That is one more reason the new solver
fits slant ranges directly (chapter 3): the prototype rejected such ranges.

### Three ranges: allowed, but unchecked

Chapter 5 asks for one range more than there are unknowns. For depth the
solver makes an exception and accepts three ranges for its three unknowns,
because at sea three may be all there are, and a poor depth can do more harm
than none. 95% position error, 4000 m deep, range errors 5 m, release within
300 m of the middle of the survey (simulated):

| Three ships | Depth given, exact | Depth given, 100 m too shallow | Depth fitted |
|---|---|---|---|
| All round, 1.5 × depth | 12 m | 13 m | 12 m |
| All round, 0.4 × depth | 27 m | 122 m | 25–28 m |
| One side, 1.5 × depth | 11 m | 96 m | 28–32 m |
| One side, 0.4 × depth | 28 m | 372 m | 62–65 m |

Why can three ranges do without the depth at all? Every squared range contains
the same depth², so subtracting one squared range from another cancels it
(`_first_estimates` in chapter 5 uses exactly this). What is left fixes east and
north, as long as the ships are not in a line.

**The price is that nothing checks the answer.** Three unknowns can always
match three ranges exactly, so the misfit is zero even when a range is wrong.
In a simulated survey with one range 200 m too long, the fix was 163 m off from
1.5 × the depth and 369 m off from 0.4 ×, and the misfit still said 0.0 m. So the
solver adds the `no_spare` warning. It suggests two checks:

- **Compare the fitted depth with the echo sounder's.** A large difference
  means a range is wrong. A small one is encouraging but no proof: the 200 m
  mistake changed the fitted depth by 114 m and 53 m in those two surveys.
- **Take a fourth range.** Then the misfit shows the mistake.

### `depth_poor`

The warning fires when the 95% depth interval is wider than 2% of the depth.
Why 2%? An echo-sounder depth is good to about 1–2% (it also assumes a sound
speed), so a fitted depth less certain than that tells you nothing new. The
message suggests using the known depth instead.

## Sound speed

### The problem

The deck unit does not measure distance. It measures **time** and multiplies
by an assumed speed of sound, usually 1500 m/s. The real average speed along
the path depends on temperature, salinity and pressure, and is typically a
little different. If the real speed is 2% slower than assumed, the sound takes
longer and **every range comes out 2% too long**.

The solver models this with one factor **k**:

```
measured range = k × true distance
```

and the true average sound speed is (assumed speed) / k.

### How

With `fit_sound_speed=True`, k becomes an unknown, starting at 1. Its
Jacobian column is just the true distance ρ, because increasing k by 0.01
lengthens each predicted range by 1% of itself. It needs one range more than
the unknowns: 4 with depth given, 5 with depth fitted too.
`fix.sound_speed_factor` is k, and `fix.sound_speed_sigma(σ)` its uncertainty
(0.001 means 0.1%).

### Why it matters

A 2% error in sound speed on a 5 km range is 100 m, much bigger than any
random error. How it hurts depends again on geometry (the snippet at the end
of this chapter reproduces these numbers):

| Layout | Ignoring k | Fitting k |
|---|---|---|
| Ships all round | position exact, but **rms misfit 144 m** | exact, k = 1.0200 |
| Ships on one side | **position 214 m off**, rms only 37 m | exact, k = 1.0200 |

With ships all round, the stretch of every range cancels out in position but
shows up loudly as misfit: a large rms is a clue to try `fit_sound_speed`.
With ships on one side it is worse: the error moves the answer and hides in the
position, leaving a modest misfit.

### When it can be found

| Layout | k ±1σ, depth given | k ±1σ, depth fitted too |
|---|---|---|
| One circle of ships | 0.03% | 11%: cannot be found |
| One circle + one range overhead | 0.03% | 0.07% |
| Two circles, 2 km and 8 km | 0.02% | 0.03% |

**With depth given**, k is easy to find: GPS fixes the true horizontal
distances, so a uniform stretch of all ranges stands out. But beware: any error
in the depth you gave is then absorbed into k. The factor then corrects
the ranges to *your* depth, not to the true sound speed.

**With depth fitted too**, the ships must be at **different distances** from
the release. From a single circle, every ship is at the same distance and has
the same range. Then "deeper" lengthens every range by the same amount, and so
does "slower sound": the two are indistinguishable. A range from overhead
(almost all depth) together with ranges from far off (mostly horizontal)
separates them, because depth and sound speed affect those ranges in different
proportions.

### `sound_speed_poor`

The warning fires when the 95% interval on k is wider than ±1%. The nominal
1500 m/s is usually within a couple of percent of the true mean speed, so a
fitted factor less certain than ±1% adds little.

## Back to the example survey

The example has only three ranges, so it cannot fit the sound speed. Its
residuals are all negative (−9.7, −10.5, −16.4 m): every
measured range is shorter than predicted. That is the signature of a
systematic error, such as a given depth slightly too large or a sound speed
assumed slightly too slow.

It can fit the depth, unchecked: 4730 ± 6 m instead of the 4744 m given, and
the position moves by 10 m. The difference of 14 m (0.3%) is well within an echo
sounder's error, so nothing suggests a wrong range. A fourth or fifth range,
ideally one from nearly overhead, would tell depth and sound speed apart.

## Try it yourself

```python
import math
from releasefinder.geodesy import LocalFrame, geodetic_to_ecef
from releasefinder.solver import geometry_warnings, locate

frame = LocalFrame(30.0, 20.0)                     # the true release is here
release = geodetic_to_ecef(30.0, 20.0, -4000.0)    # 4000 m down


def survey(bearings_deg, radius_m=6000.0, factor=1.02):
    """Ranges as a deck unit would report them if the true sound speed were
    2% slower than it assumes: every range 2% too long."""
    lats, lons, ranges = [], [], []
    for b in bearings_deg:
        east = radius_m * math.sin(math.radians(b))
        north = radius_m * math.cos(math.radians(b))
        lat, lon, _ = frame.to_geographic(east, north)
        lats.append(lat)
        lons.append(lon)
        ranges.append(factor * math.dist(geodetic_to_ecef(lat, lon), release))
    return lats, lons, ranges


def miss_m(fix):
    east, north, _ = frame.to_local(fix.lat, fix.lon)
    return math.hypot(east, north)


for name, bearings in [("all round", [0, 60, 120, 180, 240, 300]),
                       ("one side", [30, 60, 90, 120, 150])]:
    lats, lons, ranges = survey(bearings)
    plain = locate(lats, lons, ranges, depth_m=4000)
    fitted = locate(lats, lons, ranges, depth_m=4000, fit_sound_speed=True)
    print(f"{name:9}: ignoring k -> {miss_m(plain):5.1f} m off, rms {plain.rms_m:5.1f} m | "
          f"fitting k -> {miss_m(fitted):4.2f} m off, k = {fitted.sound_speed_factor:.4f}")

# Fitting depth and k together from one circle: they cannot be separated.
lats, lons, ranges = survey([0, 60, 120, 180, 240, 300])
both = locate(lats, lons, ranges, 4000, fit_depth=True, fit_sound_speed=True)
print([w.code for w in geometry_warnings(both, range_sigma_m=5.0)])
```

Next: [9. The app](09-the-app.md)
