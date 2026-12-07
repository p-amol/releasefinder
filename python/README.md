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
| `Distance (km)` | Measured slant range to the release |
| `Depth (km)` | Vertical distance from transducer to release; blank or 0 if the range is already horizontal |

## License

MIT.
