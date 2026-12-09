# 9. The app

**Files:** `python/src/releasefinder/app.py` (the page),
`python/src/releasefinder/plot.py` (the maps),
`python/src/releasefinder/__main__.py` (the `releasefinder` command).

The app is the original prototype's user interface. It still calls the
prototype solver (`triangulation.py`, chapter 3). Moving it to the new solver,
and fixing the issues listed at the end of this chapter, is roadmap step 2.

## How a Streamlit app runs

[Streamlit](https://streamlit.io) turns a plain Python script into a web
page. Its model is unusual, and once you know it the code reads easily:

- **The whole script runs from top to bottom every time the user does
  anything**: ticks a box, edits a cell, clicks a button.
- Each widget call (`st.checkbox(...)`, `st.button(...)`) both **draws** the
  widget and **returns its current value**. `st.checkbox("Use Example Data")`
  returns `True` or `False`; `st.button(...)` returns `True` only on the run
  triggered by the click.
- Output calls (`st.metric`, `st.dataframe`, `st.pyplot`) add things to the
  page in the order they run.
- `with st.sidebar:` puts everything inside that block in the left sidebar.

So `main()` is not an event loop. It is a recipe that is re-run, and the
widgets remember their state between runs.

## What `main()` does, in order

1. **Page setup.** Title and description.
2. **Sidebar inputs.**
   - "Use Example Data" loads the three-range example (`load_example_data`).
   - An optional CSV upload, checked by `validate_input_data`. It needs the
     columns `Latitude`, `Longitude`, `Distance (km)` and `Depth (km)`, and it
     drops rows with missing or out-of-range values.
   - An optional anchor-drop position.
   - Map type ("Standard Map" or "3D Visualization") and a bathymetry option.
   - The **Calculate** button.
3. **Data table.** `st.data_editor` shows the data as an editable table. A
   blank depth is treated as 0, meaning "this range is already horizontal".
4. **Calculation**, when Calculate was clicked and there are at least 3
   complete rows:
   - converts slant ranges to horizontal distances (`horizontal_distances`);
   - calls the prototype solver (`find_optimal_location`);
   - shows the position, the mean squared error in km² and, if given, the
     distance to the anchor drop;
   - shows a per-row table of measured and computed distances;
   - draws the chosen map;
   - offers the result as a CSV download.
5. **"About This Tool"**, a collapsible help text.

Any exception during the calculation is caught and shown as an error message
instead of crashing the page.

## The maps: `plot.py`

`plot_cartopy_map` draws a static map with
[Cartopy](https://scitools.org.uk/cartopy/), a map-drawing library built on
Matplotlib. It shows the ship positions, a circle of the horizontal range
around each, the estimate and the anchor drop. With "Show Ocean Bathymetry"
it adds Natural Earth depth layers, which Cartopy downloads the first time
they are drawn.

`create_plotly_3d_map` draws an interactive [Plotly](https://plotly.com/python/)
figure you can rotate. Despite the name, everything is drawn at height 0.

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

## Known issues (roadmap items 7–10)

These are why the app needs work before it uses the new solver:

7. **Circles too narrow east–west.** `plot.py` converts kilometres to degrees
   by dividing by 110 for both directions. A degree of longitude is shorter
   than 110 km away from the equator (chapter 2), so the circles come out too
   narrow east–west: about 30% at 45° latitude.
8. **Bathymetry failures are not caught.** The `try` around the bathymetry
   layers only covers *adding* them. The download happens later, when the
   figure is drawn (`st.pyplot`), outside the `try`, so a failed download
   still produces an error.
9. **The "3D" view is flat.** Everything is at z = 0.
10. **Invalid CSV rows vanish silently.** `validate_input_data` drops rows
    with missing or out-of-range values without saying which, or that it
    did.

Roadmap step 2 also adds survey guidance to the app (survey radius, GPS-to-
transducer offset, timing of positions), and switches it to `locate()`, which
gives the error ellipse and warnings from chapters 6 and 7.

## Try it yourself

Start the app (from `python/`):

```bash
.venv/bin/releasefinder
```

It opens in your browser. Click **Calculate Sensor Position** with the
example data. The result, 0.003664°, 77.362791°, is the prototype's; the
new solver gives 0.003617°, 77.362780°, about 5 m away (chapter 3).

To see issue 10, run this in Python:

```python
import pandas as pd
from releasefinder.app import validate_input_data

df = pd.DataFrame({
    "Latitude": [0.01, 95.0, 0.02],          # 95 is not a valid latitude
    "Longitude": [77.3, 77.3, None],         # a missing longitude
    "Distance (km)": [5.1, 5.2, 5.0],
    "Depth (km)": [4.7, 4.7, 4.7],
})
print(validate_input_data(df))               # two rows gone, and no message
```

Streamlit may print a few warnings first, because it is not running as an
app. They are harmless here.

Next: [10. Tests](10-tests.md)
