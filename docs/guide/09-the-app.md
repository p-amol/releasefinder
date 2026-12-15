# 9. The app

**Files:** `python/src/releasefinder/app.py` (the page),
`python/src/releasefinder/plot.py` (the map and the 3-D view),
`python/src/releasefinder/__main__.py` (the `releasefinder` command).

The app is a web page that runs on your own computer. It uses the solver from
chapters 5–8 and works without an internet connection.

## How a Streamlit app runs

[Streamlit](https://streamlit.io) turns a plain Python script into a web
page. Its model is unusual, and once you know it the code reads easily:

- **The whole script runs from top to bottom every time the user does
  anything**: ticks a box, edits a cell, clicks a button.
- Each widget call (`st.checkbox(...)`, `st.button(...)`) both **draws** the
  widget and **returns its current value**. `st.checkbox("Use example data")`
  returns `True` or `False`; `st.button(...)` returns `True` only on the run
  triggered by the click.
- Output calls (`st.metric`, `st.dataframe`, `st.pyplot`) add things to the
  page in the order they run.
- `with st.sidebar:` puts everything inside that block in the left sidebar.

So `main()` is not an event loop. It is a recipe that is re-run, and the
widgets remember their state between runs.

Streamlit runs a small web server on your machine (`localhost`) and your
browser shows the page. Nothing goes over the internet, which is why it works
at sea.

## What `main()` does, in order

1. **Sidebar: data.**
   - "Use example data" loads the three-range example survey
     (`load_example_data`).
   - An optional CSV upload, read by `read_survey_csv`. It needs the
     columns `Latitude`, `Longitude` and `Distance (km)` (the measured slant
     range), and keeps only the usable rows (see "Rows that cannot be used"
     below).
2. **Sidebar: release depth.** One depth for the release: water depth minus
   the release's height above the seabed minus the transducer's depth. "Fit
   the depth from the ranges" turns it into a starting guess (chapter 8).
3. **Sidebar: options.**
   - The **typical range error** σ (chapter 6), which sizes the error ellipse
     and the warnings.
   - "Fit a sound-speed factor" (chapter 8).
   - An optional anchor-drop position.
   - Map or 3-D view, and the **Calculate position** button.
4. **The table** of ship positions and ranges, editable in place
   (`st.data_editor`).
5. **Calculation.** If there are enough complete rows (3, or more when fitting
   sound speed, `ranges_needed()` in chapter 5), clicking Calculate calls `locate()` and
   then `show_results()`. Too few rows produce a warning saying how many are
   needed.
6. **"About this tool"**, a collapsible help text.

## What `show_results()` shows

- **The position**, the **depth** (marked "given" or "fitted"), the **RMS
  misfit** in metres, and the distance from the anchor drop if one was entered.
- The fitted depth or **sound-speed factor** with its 95% interval, when
  fitted. For k, it also gives the implied mean sound speed, if the deck unit
  assumed 1500 m/s.
- **The 95% error ellipse**: its size and the direction of its long axis.
- **Warnings**: a non-converged solve, and every geometry warning from
  chapter 7, as plain messages.
- **A table** of measured and predicted range and the misfit, per ship.
- **The map** or the 3-D view.
- **Export**: a CSV file with the position, depth, sound-speed factor, misfit,
  ellipse and warning codes.

The map is drawn inside its own `try`. If it ever failed to draw, the page
would show an error *for the map* and keep everything else, including the
export. The previous version lost the export with the map.

## The map: `survey_map` in `plot.py`

![The app's map of the example survey](figures/app_map.png)

`survey_map(lats, lons, slant_ranges_m, fix, anchor=..., range_sigma_m=...)`
draws the survey with Matplotlib alone. No map data is downloaded, so it
cannot fail offline. It shows:

- the ships, numbered as in the table;
- each range as a **circle** of horizontal distance around its ship. That is
  the true distance (range ÷ sound-speed factor) seen from above, at the
  fix's depth. A range shorter than the depth (possible with noise from
  nearly overhead) has no circle;
- the **fix**, the **mirror-image fit** if there is one (chapter 7), and the
  anchor drop with its distance;
- the **95% error ellipse**, in an inset beside the map. It is tens of metres
  across while the survey spans kilometres, so on the map itself it would be
  smaller than the fix's symbol.

**How the axes work.** Everything is placed in **metres east and north of the
fix**, using the exact local frame from chapter 2, with equal scales in both
directions. So a circle on the ground is a circle on the screen at any
latitude, and the map works across ±180°. The grid lines are then put where
round latitudes and longitudes fall (`_degree_ticks`), so you can still read
positions in degrees.

**Why no background map?** A coastline and bathymetry background needs map
data. The previous version downloaded it at run time (with Cartopy) and so
broke at sea. At survey scale the world-scale data shows little anyway (one
or two flat colours over a few kilometres of deep water). A background from
data bundled with the app is noted in the roadmap as a future idea for the PC
version.

## The 3-D view

`survey_3d(lats, lons, slant_ranges_m, fix, anchor=None)` in `plot.py`
draws an interactive [Plotly](https://plotly.com/python/) figure that you can
turn with the mouse. Plotly draws in the browser with its own JavaScript,
which Streamlit ships with, so it needs no internet.

![The 3-D view of the example survey](figures/app_3d.png)

What it shows:

- **The ships** on a pale sea surface, numbered as in the results table.
- **The release** (orange) at its depth, straight below the fix, with a
  dashed line from the surface down to it.
- **The slant ranges**: a line from each ship down to the release. Hover over
  one to see the measured range and its misfit.
- **The range circles at depth.** A measured range S says the release lies
  on a sphere of radius S round the ship. The release is also at depth d, so
  it lies on the horizontal plane at depth d. A sphere and a plane meet in a
  circle of radius √(S² − d²) (Pythagoras again, chapter 1). These circles
  cross at the release: the 2-D map shows the same circles seen from above.
- The anchor drop (on the surface) and any mirror-image fit (at depth), if
  there are any.

### Drawn in the solver's frame

The old view plotted longitude and latitude in degrees and put everything at
height 0. Degrees are a poor ruler (chapter 2): away from the equator a
degree of longitude is shorter than a degree of latitude, so the picture was
stretched, and the circles were sized with a rough 110 km per degree.

`survey_3d` instead uses `LocalFrame(fix.lat, fix.lon)`, the same east /
north / up frame in metres as the map and the solver, and converts to km
for the axes. The release is at (0, 0, −depth), exactly where the solver
put it. `aspectmode="data"` tells Plotly to use the same scale on all three
axes, so 1 km is 1 km in every direction and the steep angles of the slant
ranges are true. (The ships' own height, `up`, is a few tenths of a metre
below zero: the curvature drop from chapter 2.)

### How the tests check a picture

A picture is hard to test by eye, but its numbers are easy. The tests in
`tests/test_plot.py` take every shared survey and read the drawn
coordinates back out of the figure:

- the release is at (0, 0) and at minus the fitted depth;
- each slant line is as long as the distance the solver predicted for that
  ship, to 1 cm;
- each circle lies at the release depth, is centred under a ship and has
  radius √(S² − d²).

Moving the release back to the surface, the old behaviour, makes 14 of them
fail.

## The `releasefinder` command: `__main__.py`

`pyproject.toml` declares a command:

```toml
[project.scripts]
releasefinder = "releasefinder.__main__:main"
```

When the package is installed, this creates a `releasefinder` program that
calls `main()` in `__main__.py`. That function finds `app.py` next to itself
and runs `streamlit run app.py` as if you had typed it. The file is named
`__main__.py` so that `python -m releasefinder` works too.

## CSV files from the earlier version

The earlier version had a depth column per row (`Depth (km)`). Such files
still load: `depth_from_old_column` takes the median of that column as the
release depth, and the sidebar says so.

## Rows that cannot be used

A survey file typed at sea often has a slip in it: an empty cell, a letter
O for a zero, a minus sign lost. Quietly leaving such a row out is
dangerous, because the answer then rests on fewer ranges than the user
thinks. So the app says what it left out and why.

`check_rows(df)` does the checking and knows nothing about Streamlit, which
makes it easy to test. For every row it collects all the reasons it cannot
be used:

| Problem | Example message |
|---|---|
| empty cell | `Longitude is empty` |
| not a position | `Latitude 'north' is not a position (write 12.5761 or 12 34.567)` |
| minutes too large | `Latitude '45 61' has 61 minutes; minutes must be below 60` |
| off the globe | `Latitude 95 is outside -90 to 90` |
| range not a number | `Distance (km) 'x' is not a number` |
| range not positive | `Distance (km) -1 is not positive` |

It returns the usable rows (with the columns converted to numbers) and a
list of `(index, reason)` pairs. A completely empty row is not a problem,
only a blank line, so it is dropped without comment.

Positions are read by `parse_coordinate` (next section). For the slant range
the trick is `pd.to_numeric(..., errors="coerce")`: it turns anything it
cannot read as a number into NaN ("not a number"). A cell that was filled in
but became NaN must therefore hold text.

One catch: pandas reads `inf` and `-inf` as numbers (infinity). An infinite
slant range is positive, so it used to pass every check and reach the
solver. `check_rows` therefore also calls a value that is not finite
(`math.isfinite`) "not a number". The Kotlin port (chapter 15) found this.

The same check runs in two places, and each names rows the way the user
will look for them:

- **An uploaded file** (`read_survey_csv`): by its **line in the file**,
  e.g. "Line 5", so it can be found in a text editor or spreadsheet. The
  header is line 1, so the row with index `i` is on line `i + 2`. For that to
  hold, the file is read with `skip_blank_lines=False`: pandas would
  otherwise skip blank lines and every later number would be off.
- **The table on the page**: by its **row in the table**, "Row 3" (`i + 1`),
  for a row someone has started but not finished.

`describe_problems` writes the list, at most ten lines and then "… and 5
more", so a badly broken file does not fill the screen. If no row at all is
usable, the app reports an error and keeps the data it had, instead of
pretending the file loaded.

## Positions in two formats

GPS units and ship logs usually show positions in **degrees and minutes**
(12°34.567'N), while software usually wants **decimal degrees** (12.576117).
Converting by hand at sea invites mistakes, so the app takes either, in the
same cell, the table and CSV files alike:

| Written | Means |
|---|---|
| `12.576117` | decimal degrees |
| `12 34.567` | 12 degrees and 34.567 minutes = 12 + 34.567/60 = 12.576117 |
| `-12 34.567` | the same, south (or west, for a longitude) |

The rule is simple: **a space separates degrees from minutes**. No space
means decimal degrees. There is no degree sign, because the phone app's
number keypad has none, but it has a space and a minus key; both apps take
the same text, so a file works in either. Minutes must be below 60, and the
degrees must be whole (`12.5 30` is refused: is it 12.5° and 30', or a
typing slip?).

`parse_coordinate(raw)` tries the two patterns (regular expressions, see
`DEGREES_MINUTES` and `DECIMAL`) and returns the value, or a reason that
completes the message ("… is not a position (write 12.5761 or 12 34.567)").

**The sign belongs to the whole value.** `-0 30` is half a degree south. A
program that takes the sign from the degrees as a number gets it wrong,
because −0 is just 0, and the position jumps to the northern hemisphere.
Near the equator or the Greenwich meridian this is a real risk, and the
example survey has exactly such positions (`-0 00.52026`). A mutation check
(taking the sign from the degrees) fails three tests.

To keep what the user wrote, the table's position columns are now **text
columns**, and `read_survey_csv` reads positions as text (`dtype=str`), so a
loaded file shows `12 34.567` as written, and decimal degrees keep their
digits (`0.020340`, not `0.02034`). The result shows the fix in both
formats: decimal degrees in the large figures, and under them
`In degrees and minutes: 0°00.2170'N, 77°21.7668'E`, four decimals of a
minute (about 0.2 m), as precise as six decimals of a degree. The minutes are
rounded before the degrees are split off, so 10.9999999° shows as
`11°00.0000'N`, not `10°60.0000'N`.

`testdata/example_equator_degmin.csv` is the example survey written in
degrees and minutes; both apps' tests read it and must find the same fix as
`example_equator.json`.

Later, a **Positions in** switch was added, because not every phone keypad
has the space and minus keys this rule needs: in degrees and minutes the
table has separate degrees and minutes columns and an N/S or E/W choice.
Chapter 20 explains it.

## Descriptions for screen readers

Someone using a screen reader hears a picture or a table only through a
short text description, the `alt=` argument (as in "alternative text"). The
app gives one to each table, to the map and to the 3-D view. A good
description says what the display **tells you**, not what kind of display it
is: "Map: the range circles of 3 ship positions cross at the fix, 0.003617°N
77.362780°E", rather than "a map". The text is built from the result, so it
stays true for every survey.

`alt=` arrived in Streamlit 1.65, which `pyproject.toml` now requires as a
minimum (1.65 still runs on Python 3.10; later releases need 3.11).
The test `test_every_display_is_described_for_screen_readers` reads the
descriptions back from the app and checks that none is missing.

## Survey guidance

The best solver cannot rescue a poor survey, so the app gives advice in two
places.

**Before the survey**, a collapsed "Survey guidance" section at the top of
the page (the text is `SURVEY_GUIDANCE`): steam out to 1.5 × the depth,
surround the release, add a range from overhead if the depth is uncertain,
enter the transducer's position rather than the GPS antenna's, note the
position at the moment of each ping, and set the typical range error. Above
the text, two pictures show what to measure and enter. They are PNG files
inside the package (`images/`), so they work offline, and the README and the
Android app use the same ones. `docs/images/make_survey_images.py` draws them;
change the script, not the files.

**After a calculation**, `radius_advice` looks at how far out this survey's
ships actually were, and adds a blue note when they were mostly close in.

### Why 1.5 × the depth

Chapter 3 showed that a range error of 1 m moves the horizontal position by
S/h metres, where S is the slant range and h the horizontal distance. With
h = r × depth, Pythagoras gives S/h = √(1 + 1/r²). To check that this really
drives the answer, four ships were placed evenly round a release 4744 m deep
at different radii, and the solver's 95% ellipse measured (σ = 5 m):

| radius / depth | S/h | ellipse semi-major |
|---|---|---|
| 0.2 | 5.10 | 44.3 m |
| 0.4 | 2.69 | 23.4 m |
| 0.7 | 1.74 | 15.1 m |
| 1.0 | 1.41 | 12.3 m |
| 1.5 | 1.20 | 10.4 m |
| 2.0 | 1.12 | 9.7 m |
| 3.0 | 1.05 | 9.1 m |

The ellipse is exactly proportional to S/h. Most of the gain is had by 1.5:
doubling the steaming to 3 × the depth shrinks the ellipse by only another
13%, and longer ranges are in practice noisier (weaker echoes, more bending of
the sound path). The example survey, at about 0.4 × the depth, has an
ellipse more than twice as large as it would have been.

### `horizontal_distances_m` and `radius_advice`

`horizontal_distances_m(fix, lats, lons)` puts each ship in the local frame
centred on the answer (chapter 2) and takes √(east² + north²).

`radius_advice` takes the **median** of these distances, the middle value
once they are sorted, and divides by the depth. The median rather than the
mean, because a careful surveyor may add one range from overhead on purpose
(for the depth); with the mean that single short distance would drag the
average down and set off the advice. If the ratio r is below 1.5 it
returns a note with √(1 + 1/r²) for this survey and for 1.5, otherwise
`None`. It is shown with `st.info` (blue), not `st.warning` (yellow): the
result is not wrong, the advice is for next time.

### The GPS offset and the ping time

These two are not random errors, so the error ellipse does not include them:

- **The GPS antenna** may be tens of metres from the transducer. If the ship
  heads the same way at every ping, every position is shifted the same way
  and the answer moves with it; if it heads different ways, the shifts point
  in different directions and the fit gets worse.
- **The ping time.** The sound goes down and back, about 6 s at 4500 m. A
  ship drifting at 1 m/s moves 6 m during one ping, and 60 m in the minute
  before someone writes the position down.

The roadmap's "Future ideas" includes reading the GPS from the ship's
computer at the moment of each ping, which would remove the second problem.

## Try it yourself

Start the app (from `python/`):

```bash
.venv/bin/releasefinder
```

It opens in your browser. Click **Calculate position** with the example data:
0.003617°N, 77.362780°E, with an RMS misfit of 12.6 m and no warnings. Then
tick "Fit the depth from the ranges" and calculate again: the depth becomes
4730 m, the misfit 0.0 m, and a warning explains why that is no proof.

To draw the map yourself:

```python
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from releasefinder.plot import survey_map
from releasefinder.solver import locate

case = json.loads(Path("../testdata/synthetic_straight_track.json").read_text())
st = case["stations"]
lats, lons = [s["lat"] for s in st], [s["lon"] for s in st]
ranges = [s["slant_range_km"] * 1000 for s in st]
fix = locate(lats, lons, ranges, depth_m=case["depth_km"] * 1000)
survey_map(lats, lons, ranges, fix).savefig("/tmp/straight_track_map.png")
print("mirror-image fit at", fix.alternative.lat, fix.alternative.lon)
```

Open `/tmp/straight_track_map.png`: the ships in a line, and the fix and its
mirror image on either side.

Next: [10. Tests](10-tests.md)
