# releasefinder (Python)

Locate an acoustic release (or any seafloor transponder) from slant ranges
measured by a ship at known positions. This is the reference implementation;
see the [repository README](https://github.com/p-amol/releasefinder) for the
whole project.

## Install and run

```bash
pip install -e ".[dev]"    # from this folder
releasefinder              # opens the Streamlit app in your browser
pytest                     # run the tests
```

## Input

One row per ship position, entered in the app or uploaded as CSV:

| Column | Meaning |
|---|---|
| `Latitude`, `Longitude` | Ship (transducer) position in decimal degrees |
| `Distance (km)` | Measured slant range from the transducer to the release |

The release depth is entered once in the app (water depth minus the release's
height above the seabed minus the transducer depth), or fitted from the ranges.
Files from the earlier version with a per-row `Depth (km)` column still load:
the median of that column is used as the depth.

The app works offline: nothing is downloaded while it runs.

## License

MIT.
