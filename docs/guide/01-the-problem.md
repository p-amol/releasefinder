# 1. The problem

## What we are looking for

An oceanographic **mooring** is a line of instruments held up by floats and
held down by an **anchor** on the seafloor. Between the anchor and the line
sits an **acoustic release**: a device that, when the ship sends it a coded
sound signal, lets go of the anchor so the instruments float up.

The release can also answer acoustically. The ship's **transducer** (an
underwater loudspeaker and microphone) sends a ping, the release replies, and
the ship's **deck unit** measures the round-trip time. Half that time,
multiplied by an assumed speed of sound (usually 1500 m/s), is the **slant
range**: the straight-line distance from the transducer to the release.

When a mooring is deployed, the anchor is dropped at a known GPS position. But
it falls through 4–5 km of water and drifts on the way down, so the release
ends up somewhere else, often a few hundred metres away. To recover the
mooring later, or just to report where it really is, we want its true
position on the seafloor.

## The measurement

![Side view: ship, slant range, depth and horizontal distance](figures/geometry.png)

For each ping we know:

- where the ship (transducer) was: latitude and longitude from GPS;
- the slant range **S**, from the deck unit;
- roughly how deep the release is: the **depth d**, from the echo sounder
  (water depth minus the release's height above the seafloor minus the
  transducer's depth below the surface).

By Pythagoras, the slant range, the depth and the **horizontal distance h**
from the ship to the point above the release form a right-angled triangle:

```math
S^2 = h^2 + d^2
```

## One range is not enough

One range tells you the release is somewhere on a sphere of radius S around
the transducer. Cut that sphere at depth d and you get a circle on the
seafloor: the release is somewhere on that circle.

Take ranges from three different ship positions and you get three circles.
Where they cross is the release. Here is the real example survey that ships
with this repository (`testdata/example_equator.json`): three ranges, 4.7 km of
water, just south of the equator in the Indian Ocean.

![Top view of the example survey: three circles meeting at the fix](figures/range_circles.png)

Real measurements have errors, so the circles never meet at exactly one
point. The solver's job is to find the point that **best fits** all the
ranges, and to say how good that fit is. For this survey the best fit is
about 360 m from where the anchor was dropped.

## Why this is harder than it looks

These four difficulties drive most of the code:

1. **The Earth is not flat, and degrees are not metres.** A degree of
   longitude is 111 km at the equator and 56 km at 60° latitude. Chapter 2.
2. **Measurement errors.** Ranges are off by a few metres, the depth is not
   known exactly, and the deck unit's sound speed is only an assumption.
   Chapters 4, 6 and 8.
3. **Geometry.** If all the ranges come from one side, or from ships in a
   straight line, the circles cross at a shallow angle, or cross at two
   places. Chapter 7.
4. **Honesty.** A position without an uncertainty is not very useful. Chapter 6.

## The words used in the code

| In the code | Meaning |
|---|---|
| `station` / `ship` | One ship position at which a range was measured |
| `slant_ranges_m`, `ranges`, `S` | Measured slant ranges, metres |
| `depth_m` | Depth of the release below the transducer, metres |
| `Fix` | The solver's answer: position, depth, residuals, uncertainty |
| `residual` | Measured range minus the range the model predicts |

## Try it yourself

```python
import json
from pathlib import Path

case = json.loads(Path("../testdata/example_equator.json").read_text())
for s in case["stations"]:
    S = s["slant_range_km"] * 1000
    d = case["depth_km"] * 1000
    h = (S**2 - d**2) ** 0.5
    print(f"slant {S:.0f} m, depth {d:.0f} m -> horizontal {h:.0f} m")
```

All three horizontal distances are about 2 km, while the water is 4.7 km
deep. In other words, the ship was nearly overhead. Chapter 3 explains why
that matters.

Next: [2. Coordinates](02-coordinates.md)
