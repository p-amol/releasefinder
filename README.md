# releasefinder

Locate an acoustic release (or any seafloor transponder) from slant ranges
measured by a ship at known positions.

The ship ranges to the release from several positions around the drop site.
Each range is a sphere around the ship's position; `releasefinder` finds the
seafloor position that best fits all of them and reports how far it is from
the anchor-drop position.

## Repository layout

| Folder | Contents |
|---|---|
| `python/` | Python package `releasefinder`: solver, plots and a Streamlit app. The reference implementation. |
| `android/` | Kotlin Android app for use at sea (in progress). See [android/README.md](android/README.md). |
| `testdata/` | Survey cases with expected results, shared by the Python and Kotlin test suites so the two stay in agreement. |
| `docs/` | Roadmap, and a [guide to the code](docs/guide/README.md) that explains the methods step by step. |

## Python quick start

```bash
cd python
pip install -e ".[dev]"
releasefinder            # opens the Streamlit app in your browser
pytest                   # run the tests
```

See [python/README.md](python/README.md) for the input format.

## Survey tip

Range from positions spread around the drop site, ideally on a circle with a
radius of more than 1.5 × the water depth. Ranges taken close to overhead
locate the release poorly in the horizontal.

## License

MIT. See [LICENSE](LICENSE).
