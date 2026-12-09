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
   - An optional CSV upload, checked by `validate_input_data`. It needs the
     columns `Latitude`, `Longitude` and `Distance (km)` (the measured slant
     range), and keeps only complete rows with valid values.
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
   depth or sound speed, chapter 5), clicking Calculate calls `locate()` and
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

`create_plotly_3d_map` draws an interactive [Plotly](https://plotly.com/python/)
figure you can rotate, from the new fix. Plotly runs in the browser and needs
no internet. Despite the name, everything is still drawn at height 0. That is
roadmap item 9, due in the next part of step 2.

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

## Still to do (roadmap step 2, second part)

- **Item 9:** the 3-D view should show depth.
- **Item 10:** CSV rows that are dropped as invalid should be reported.
- **Survey guidance** in the app: survey radius, GPS-to-transducer offset,
  and taking the ship's position at the moment of each ping.

## Try it yourself

Start the app (from `python/`):

```bash
.venv/bin/releasefinder
```

It opens in your browser. Click **Calculate position** with the example data:
0.003617°N, 77.362780°E, with an RMS misfit of 12.6 m and no warnings. Then
tick "Fit the depth from the ranges" and see the warning that four ranges are
needed.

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
