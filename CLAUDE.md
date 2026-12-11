# releasefinder

Locates an acoustic release on the seafloor from ship slant ranges. Python is
the tested reference implementation; the Kotlin Android app (`android/`)
must agree with it on the shared cases in `testdata/`. The roadmap's plan is
done and released (tags `v0.1.0` onward; releases in `CHANGELOG.md`). `docs/roadmap.md` keeps
the original review and the unscheduled future ideas; current known issues
are in `README.md`.

## Working here

- Explain every change to the user: what changed, why, and the idea behind it
  (maths, tooling or git). Work in small steps, one idea per commit, and pause
  at natural checkpoints.
- Never commit to `main`. Work on a branch, push it, and open a pull request.
- Commit messages follow Conventional Commits (`feat:`, `fix:`, `docs:`,
  `ci:`, `style:`, `test:`; optional scope, e.g. `feat(solver):`) with a body
  explaining why. Add each user-visible change to `CHANGELOG.md` under
  `[Unreleased]`.

## Python (`python/`)

Run from `python/`:

```bash
.venv/bin/pytest -q                             # tests
.venv/bin/ruff check .                          # lint
.venv/bin/ruff format .                         # format
.venv/bin/releasefinder                         # run the Streamlit app
```

`.venv` is self-contained (no `--system-site-packages`): it holds only what
`pyproject.toml` asks for, installed with `pip install -e ".[dev]"` as in CI.
Its interpreter is Python 3.13 from the `work` conda env, but none of that
env's packages. To rebuild it, see "Development environment" in
`python/README.md`. A new dependency goes in `pyproject.toml` (tools needed
only for development or tests in the `dev` extra), never just into `.venv`.
CI (`.github/workflows/python.yml`) runs lint, format check and tests on
Python 3.10 and 3.13.

- `geodesy.py`: exact WGS84 local east/north/up frame. Work in metres there,
  never in degrees.
- `solver.py`: fits measured slant ranges directly (Levenberg-Marquardt,
  written without SciPy so it ports line by line to Kotlin). Keep it that way.
- `triangulation.py`: the original prototype solver, no longer used by the
  app; kept for reference and still tested.
- `app.py` and `plot.py`: the Streamlit app, its map and 3-D view. Both must
  work offline (no downloads at run time); `tests/conftest.py::no_network`
  checks this.
- Test new maths against synthetic surveys with known truth (see
  `tests/test_solver.py::survey`), not only against regression values.

## Android (`android/`)

Run from `android/` (needs `ANDROID_HOME`; Gradle runs on the JDK named in
`gradle/gradle-daemon-jvm.properties`, downloaded once if missing):

```bash
./gradlew assembleDebug                         # build the debug APK
./gradlew installDebug                          # install on phone/emulator
./gradlew assembleRelease                       # release APK (signed if the key is set up)
./gradlew :core:test                            # maths tests (JUnit)
./gradlew :app:testDebugUnitTest                # app unit tests (JUnit)
./gradlew build                                 # all modules, tests, Lint
```

- `core/`: the maths, the CSV reading (`SurveyCsv.kt`), the advice
  (`Advice.kt`, same messages as `app.py`), the results export
  (`Export.kt`) and the map's geometry (`MapGeometry.kt`, from `plot.py`)
  in plain Kotlin (no Android),
  ported line by line from `python/`, with each Python test ported under
  the same name. Python's `%`
  is Kotlin's `mod()`, not `%`. Noisy tests use `java.util.SplittableRandom`,
  never `java.util.Random` (its draws for nearby seeds are alike).
  `SharedCasesTest` runs every `testdata/` case (path passed in by
  `core/build.gradle.kts`).
- `app/`: screens; uses `core`. Screen state lives in plain-Kotlin classes
  (`SurveyForm`, `ResultReport`) with JVM unit tests; composables only draw
  it and report changes. Keep user input in `rememberSaveable` so it survives process
  death.
- Versions live only in `gradle/libs.versions.toml`; use stable releases.
- No `INTERNET` permission in the manifest: the app must work offline.
- CI (`.github/workflows/android.yml`) runs `./gradlew build` on JDK 25 with
  platform 37.2; raising `compileSdk` means changing that install step too.
- The solver port must stay library-free and follow `solver.py` line by line.

## Shared test data (`testdata/`)

One JSON file per survey; both Python and Kotlin test suites load every file.
Expected values are regression values from the Python solver, not ground
truth. See `testdata/README.md`.
