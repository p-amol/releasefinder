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

## Development environment

A virtual environment of its own, holding exactly what `pyproject.toml`
lists, the same way CI installs it. From this folder, with any Python from
3.10 to 3.13:

```bash
python3.13 -m venv .venv                       # a fresh, empty environment
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"    # the package, editable, plus dev tools
```

Then:

```bash
.venv/bin/pytest -q        # tests (all should run; none skipped)
.venv/bin/ruff check .     # lint
.venv/bin/ruff format .    # format
.venv/bin/releasefinder    # the app
```

To start again from scratch, delete `.venv` and repeat. After a change to
the dependencies in `pyproject.toml`, rerun the last install line.

Optional, for AI coding assistants: Streamlit's own guidance on writing
Streamlit apps, matched to the installed version. Run from the repository
root; it adds links in `.agents/skills/` and `.claude/skills/` that point
into `python/.venv` (git ignores them). Nothing is downloaded.

```bash
cd .. && python/.venv/bin/streamlit skills --yes
```

## Input

One row per ship position, entered in the app or uploaded as CSV:

| Column | Meaning |
|---|---|
| `Latitude`, `Longitude` | Ship (transducer) position, in decimal degrees (`12.576117`) or degrees and minutes separated by a space (`12 34.567`); minus for south and west |
| `Distance (km)` | Measured slant range from the transducer to the release |

In the app, **Positions in** chooses how positions are typed: decimal
degrees, or degrees and minutes in separate columns with an N/S and E/W
choice (no space or minus sign needed). A file in degrees and minutes opens
in that format. The anchor-drop position follows the same choice, and the
result is shown in both formats. Switching formats can change the last
decimal digit (at most 0.1 m): see [Known issues](../README.md#known-issues).

The release depth is entered once in the app (water depth minus the release's
height above the seabed minus the transducer depth), or fitted from the ranges.
Files from the earlier version with a per-row `Depth (km)` column still load:
the median of that column is used as the depth.

The app works offline: nothing is downloaded while it runs. The
`releasefinder` command also turns off Streamlit's usage statistics, which
Streamlit otherwise sends from the browser when the computer is online. If you
start the app with `streamlit run` instead, add
`--browser.gatherUsageStats=false`.

## License

MIT.
