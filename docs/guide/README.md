# A guide to the releasefinder code

This guide explains the code in this repository so that you can read it,
check it and change it yourself. It assumes you know some Python and school
mathematics (Pythagoras, a little algebra, what a derivative is). Everything
beyond that, such as least squares, Jacobians, covariance and Cholesky
decomposition, is explained here from the start.

Each chapter covers one idea, says which file and function it is about, and
ends with a short **Try it yourself** section you can run. Run the snippets
from the `python/` folder with `.venv/bin/python`.

## Reading order

| # | Chapter | What you will understand |
|---|---|---|
| 1 | [The problem](01-the-problem.md) | What an acoustic release is, what a slant range is, and what "locating" it means |
| 2 | [Coordinates](02-coordinates.md) | `geodesy.py`: why we turn latitude/longitude into metres, and how |
| 3 | [The prototype](03-the-prototype.md) | `triangulation.py`: the original method, and what is wrong with it |
| 4 | [Least squares, gently](04-least-squares.md) | The idea behind every solver here: residuals, the cost, Gauss–Newton, Levenberg–Marquardt |
| 5 | [The new solver, function by function](05-the-solver.md) | `solver.py`: `locate()` and everything it calls |
| 6 | [How sure are we? Uncertainty and the error ellipse](06-uncertainty.md) | Covariance, the error ellipse, and what it does *not* cover |
| 7 | [Geometry warnings](07-geometry-warnings.md) | `geometry_warnings()`: one-sided surveys, mirror images, and the thresholds |
| 8 | [Fitting depth and sound speed](08-depth-and-sound-speed.md) | The optional unknowns, and when they can or cannot be found |
| 9 | [The app](09-the-app.md) | `app.py`, `plot.py`, `__main__.py`: how the Streamlit app works |
| 10 | [Tests](10-tests.md) | How the code is tested, and why "known truth" matters |
| 11 | [Tooling and workflow](11-tooling-and-workflow.md) | Packaging, ruff, CI, git branches, commits and pull requests |
| 12 | [The Android project](12-android-project.md) | `android/`: Gradle, the SDK, the build files, the manifest and a first Compose screen |
| 13 | [Kotlin for Python readers: the geodesy port](13-kotlin-geodesy.md) | `Geodesy.kt` and its JUnit tests, side by side with Python; the `%` trap |
| 14 | [The solver in Kotlin, and proving it agrees](14-kotlin-solver.md) | `Solver.kt`: NumPy to plain arrays, `lstsq` to normal equations, the ellipse and warnings; the shared test cases; random seeds that are not random |
| 15 | [Reading survey files in Kotlin](15-kotlin-survey-files.md) | `SurveyCsv.kt`: a CSV reader without pandas, row checks with the Python's messages, lambdas, positions in degrees and minutes |
| 16 | [The Survey tab: Compose state and the file picker](16-android-survey-tab.md) | State hoisting, `rememberSaveable` and process death, the system file picker, fitting a phone screen |
| 17 | [The Result tab](17-android-result-tab.md) | Always the current survey (`remember(form)`), sealed outcomes, the Python app's numbers word for word |
| 18 | [The map, drawn by hand](18-android-map.md) | Map geometry in metres, round-degree grid lines, drawing on a Compose `Canvas`, what tests do not see |
| 19 | [Saving and sharing the results](19-android-save-share.md) | The export CSV as in the Streamlit app, `CreateDocument`, the Share sheet and why a `FileProvider` |
| 20 | [Choosing the position format](20-position-format.md) | The decimal / degrees-and-minutes switch in both apps: a second table layout, where converting rounds, replacing a Streamlit editor's table, fitting a phone card |
| 21 | [Signing a release build](21-android-release-signing.md) | What an APK signature is, why the release key must never be lost, and how Gradle reads it from outside the repository |
| 22 | [Shrinking the release build with R8](22-android-r8-shrinking.md) | Tree shaking, renaming and keep rules; why a shrunk build must be tried on a device; `mapping.txt` for crash reports |
| – | [Glossary](glossary.md) | Short definitions of every term used |

If you only have an hour, read chapters 1, 4 and 5.

## How the pieces fit together

```mermaid
flowchart LR
    A[Ship positions<br/>lat, lon] --> G[geodesy.py<br/>to metres]
    B[Slant ranges<br/>and depth] --> S
    G --> S[solver.py<br/>locate]
    S --> F[Fix<br/>position, residuals,<br/>covariance]
    F --> E[error ellipse]
    F --> W[geometry_warnings]
    S --> APP[app.py<br/>Streamlit, offline]
    P[triangulation.py<br/>old prototype, kept for reference]
```

The app uses the new solver. The old prototype (`triangulation.py`) is kept
for reference and still tested (chapter 3). The plan is in
[`docs/roadmap.md`](../roadmap.md).

## Keeping this guide true

The figures are drawn by [`figures/make_figures.py`](figures/make_figures.py)
using the real code, so they show what the code actually does. When the solver
changes, run it again from `python/`:

```bash
.venv/bin/python ../docs/guide/figures/make_figures.py
```

The guide describes the code at the end of roadmap step 2 (pull request #13). If the
code and this guide ever disagree, the code is right and the guide needs fixing.
