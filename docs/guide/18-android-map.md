# 18. The map, drawn by hand

The Result tab now has a map like the Streamlit app's (chapter 9). It shows:

- the ships, numbered, each with its **range circle**: where the release
  could be according to that one range;
- the **fix**, where the circles cross;
- the mirror-image fit, if the ships were in a line (chapter 7);
- the anchor drop, with a dashed line and its distance;
- below the map, a legend, and the **error ellipse** enlarged in an inset,
  since it is far smaller than the survey.

There is no map library and no background map. Everything is drawn from
the survey's own numbers, so it works at sea without a connection, like the
Python map.

| File | Does |
|---|---|
| `core/…/MapGeometry.kt` | What to draw, in metres: ports `survey_map`, `_degree_ticks` and `_ellipse_points` from `plot.py` |
| `app/…/SurveyMap.kt` | Turns metres into pixels and draws on a Compose `Canvas` |

## The same split again: numbers, then pixels

As with the tabs (chapters 16 and 17), the part that can be wrong in
interesting ways is kept away from the screen. `surveyMapData(...)` works out
in plain Kotlin:

- each ship's position in **metres east and north of the fix**, with
  `LocalFrame` (chapter 3). The map is drawn in metres, not degrees, so a
  circle on the ground is round on the screen at any latitude, and nothing
  breaks at the ±180° meridian;
- each circle's radius: the range seen from above at the fix's depth,
  √(range² − depth²), after dividing by the sound-speed factor. If the range
  is shorter than the depth (noise, ship overhead), there is no circle;
- the square to show: all ships and the fix, plus 35% margin;
- the grid lines at round degrees, and their labels;
- the ellipse's outline as 120 points.

`MapGeometryTest` checks these against known truth. The main test uses
exact ranges, so every range circle must pass through the fix. It does, to
within a few metres: the map is flat, and a ship 6 km away sits about 3 m
below the flat frame (chapter 3), which a map cannot show anyway. Leave the
depth out of the radius (use the slant range as the radius) and that test
fails.

## Round degrees for the grid

The map is in metres, but people read positions in degrees, so the grid lines
go where the latitude or longitude is a round number. `niceTicks` picks
at most 5 steps of 1, 2, 2.5 or 5 times a power of ten (…, 0.01°, 0.02°,
0.025°, 0.05°, …). `degreeTicks` turns each value into a position in metres
and a label (`77.3600°E`). Across the ±180° meridian the longitudes are
first *unwrapped* (179.99 → 180.01 instead of −179.99), so the range is
increasing, and then labelled 179.9°E, 180°, 179.9°W.

Python uses Matplotlib's `MaxNLocator` for this. It also allows steps such
as 0.008, so the two apps may draw their grid lines at different, equally
round, degrees. That is cosmetic, and the code says so.

## Drawing on a Canvas

```kotlin
Canvas(Modifier.fillMaxWidth().aspectRatio(1f)) {
    val scale = size.width / (2 * map.halfSizeM)          // pixels per metre
    fun at(p: MapPoint) = Offset(
        ((p.east - (map.centre.east - map.halfSizeM)) * scale).toFloat(),
        (((map.centre.north + map.halfSizeM) - p.north) * scale).toFloat(),
    )
    drawCircle(BLUE, radius * scale, at(ship), style = Stroke(1.dp.toPx()))
    ...
}
```

- `Canvas` gives a `DrawScope`: the `size` in pixels, and `drawLine`,
  `drawCircle`, `drawRect`, `drawPath` and `drawText`.
- `at(p)` is the whole conversion. Note the minus for north. Screen pixels
  count **downwards** from the top, while north is up.
- Sizes are in `dp` (density-independent pixels) and converted with
  `toPx()`, so lines and symbols are the same physical size on every phone.
- Text on a canvas needs a `TextMeasurer`, which works out how big a text
  will be. The map uses it to leave out a grid label that would run off the
  edge, instead of cutting it off.
- `clipRect { … }` keeps circles that reach beyond the square from being
  drawn over the rest of the screen.

The colours are the Python map's colour-blind-safe blue, orange and aqua.

**For screen readers** a picture is just a picture, so the map and the inset
carry a description, as the Streamlit app's `alt` texts do: "Map: the range
circles of 3 ship positions cross at the fix, 0.003617°N 77.362780°E."

## What the tests do not see

The geometry is tested; the drawing is checked by eye on the emulator, with
the example survey and with an anchor drop (359 m, as `testdata` expects).
A mistake in `at()`, such as dropping the minus for north, would draw a
mirrored map, and no unit test would notice. Automated screenshot tests
could; they may come with CI (step 3g).

## Try it yourself

1. Add a fourth ship right above the release, with a slant range a little
   **shorter** than the depth (the ship's position as the fix's, the range
   as 4.740 km). Does it get a circle? Where in `MapGeometry.kt` is that
   decided, and why is a circle impossible?
2. In `SurveyMap.kt`, remove the minus for north in `at()`
   (`(p.north - (map.centre.north - map.halfSizeM)) * scale`). Run
   `./gradlew build`: does anything fail? Then look at the map. Undo the
   change.
3. In `niceTicks`, add `8.0` to the list of steps. Which test fails? Which
   grid lines does the example map get now?
