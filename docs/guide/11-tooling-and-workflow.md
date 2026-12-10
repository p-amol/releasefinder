# 11. Tooling and workflow

This chapter is about everything around the code: how the project is
packaged, checked and changed. None of it affects the answers, but it
is what keeps a project trustworthy as it grows.

## The repository layout

```
releasefinder/
├── python/            the Python package (the reference implementation)
│   ├── pyproject.toml     package description and tool settings
│   ├── src/releasefinder/ the code
│   └── tests/             the tests
├── android/           the Kotlin Android app (in progress; chapter 12)
├── testdata/          survey cases shared by the Python and Kotlin tests
├── docs/              roadmap and this guide
├── .github/workflows/ automatic checks on GitHub (CI)
├── CHANGELOG.md       what changed, for people
└── CLAUDE.md          working conventions for this repository
```

One repository holding several related projects is called a **monorepo**.
Here it keeps the Python reference, the future Kotlin app and the shared test
cases together, so a change to the method and its test cases land in one place.

## Packaging: `pyproject.toml`

`pyproject.toml` describes the package in a standard format that all modern
Python tools read.

- **`[build-system]`** names the tool that builds the package. Here it is
  **hatchling**: a small, modern builder.
- **`[project]`** gives the name, description, the Python versions supported
  (`>=3.10`) and the **dependencies** (numpy, pandas, streamlit, …) that
  `pip` installs with it. `[project.optional-dependencies] dev` lists extras
  for development only (pytest, ruff), installed with `pip install -e ".[dev]"`.
- **`dynamic = ["version"]`** with `[tool.hatch.version]` means the version
  number is read from `__version__` in `src/releasefinder/__init__.py`, so it
  is written in only one place.
- **`[project.scripts]`** creates the `releasefinder` command (chapter 9).
- **`[tool.pytest...]`** and **`[tool.ruff...]`** hold the settings for those tools.

### The `src/` layout

The code lives in `python/src/releasefinder/`, not `python/releasefinder/`.
This keeps you honest: Python cannot import the package just because you
happen to be in the folder. Tests import the *installed* package, the same way
a user would. `pip install -e .` (the `-e` is "editable") installs it as a
link to the source, so your edits take effect without reinstalling.

### The virtual environment

`python/.venv` is a **virtual environment**: a private set of installed
packages for this project, in a folder of its own. Its `bin/` holds a
`python` that sees only those packages, and the programs they install
(`pytest`, `ruff`, `releasefinder`). That is why the commands start with
`.venv/bin/`: no "activating" needed.

It is built from `pyproject.toml` alone (the commands are in
`python/README.md`):

- `dependencies`: what the app needs to run (numpy, pandas, Streamlit…);
- the `dev` extra, `pip install -e ".[dev]"`: tools for development only
  (pytest, ruff, and pyproj as an independent reference in the geodesy
  tests).

**Why self-contained.** The first `.venv` borrowed every package of the
`work` conda environment (`--system-site-packages`). That was quick, but it
hid two problems:

- The app ran on whatever happened to be in `work`, including pyarrow
  25.0.0, which crashed it (chapter 10). CI, which installs from
  `pyproject.toml`, never had that version.
- pyproj was in `work` but not in `pyproject.toml`, so CI skipped the four
  geodesy cross-checks that need it (`pytest.importorskip` skips a test when
  a module is missing) and nobody noticed. In the self-contained environment
  the skips showed up at once, and pyproj was added to the `dev` extra.

The rule that follows: a package the project needs goes into
`pyproject.toml`, never only into an environment. Then this computer, CI
and anyone else get the same set.

The interpreter itself (Python 3.13) is still borrowed from conda: a virtual
environment always points at an existing Python, and only its packages are
private.

## Code quality: ruff

[ruff](https://docs.astral.sh/ruff/) does two jobs:

- **`ruff format`** rewrites the layout of the code (line breaks, spacing,
  quotes) into one consistent style. Nobody has to argue about formatting, and
  diffs show only real changes.
- **`ruff check`** is a **linter**: it reads the code and points out likely
  mistakes and old-fashioned patterns. The rule groups chosen in
  `pyproject.toml` are pyflakes (F: unused names, undefined variables),
  pycodestyle (E, W), import order (I), bugbear (B: likely bugs), pyupgrade
  (UP: modern syntax), simplify (SIM), comprehensions (C4) and ruff's own (RUF).

Some real catches from this project:

| Rule | What it caught |
|---|---|
| I001 | An import added in the wrong order |
| B905 | `zip()` without `strict=`: silently drops items if two lists differ in length |
| RUF007 | Pairing neighbours with `zip(x, x[1:])` (it suggested a clearer way) |
| RUF059 | Unpacked variables that were never used |

## Continuous integration (CI)

`.github/workflows/python.yml` tells GitHub to run checks automatically on
every pull request and every push to `main` that touches `python/` or
`testdata/`. It:

1. starts a fresh Ubuntu machine;
2. installs Python, **twice**: 3.10 (the oldest supported) and 3.13 (the
   newest). Running the same checks on several versions is called a
   **matrix**;
3. installs the package with its dev extras;
4. runs `ruff check`, `ruff format --check` (fails if anything is not
   formatted) and `pytest`.

A green tick on the pull request means all of that passed on a clean machine,
not just on your laptop.

### The Android workflow

`.github/workflows/android.yml` does the same for the Android app, on every
pull request and push to `main` that touches `android/`, `testdata/` or the
workflow itself. It:

1. starts a fresh Ubuntu machine and installs **JDK 25** (`setup-java`), the
   JDK that `gradle/gradle-daemon-jvm.properties` names (chapter 12), so
   Gradle finds it instead of downloading one;
2. sets up Gradle (`gradle/actions/setup-gradle`). This **caches** Gradle's
   downloads between runs, and **validates the wrapper**: it checks that
   `gradle-wrapper.jar` in the repository is a genuine Gradle release, since
   CI runs that file;
3. installs Android platform 37.2, which the app compiles against. The
   machine has the Android SDK, but not every platform;
4. runs `./gradlew build`: it compiles, runs the `core` and `app` unit tests
   (every `testdata/` case included) and Lint, and builds the debug APK;
5. keeps the **debug APK** for 14 days as a download (an *artifact*) on the
   run's page, and the test and Lint reports when something fails.

A change to `testdata/` runs **both** workflows, so a new or changed case is
checked against Python and Kotlin at once.

To install a CI-built app on your phone, open the run (the green tick, then
**Details**, then **Summary**), download `releasefinder-debug-apk`, unzip it,
and install `app-debug.apk` (`adb install app-debug.apk`, or open the file
on the phone and allow installing from that source).

## Git: how changes are made

### Branches

`main` holds the accepted state of the project. Work never goes directly onto
it. Each piece of work gets its own **branch** (for example
`feat/solver-error-ellipse`). When it is ready, a **pull request** (PR) asks
for it to be merged into `main`, where it can be reviewed and CI can check it.

### Commit messages: Conventional Commits

Each commit is one idea, with a message in the
[Conventional Commits](https://www.conventionalcommits.org) format:

```
feat(solver): report a position error ellipse

<why the change was made, what the idea is, how it was checked>
```

The first word says what kind of change it is:

| Type | Meaning | Example from this repository |
|---|---|---|
| `feat` | a new feature | `feat(solver): optionally solve for the release depth` |
| `fix` | a bug fix | `fix(solver): search both sides of the ship track` |
| `refactor` | restructuring with no change in behaviour | `refactor(solver): solve linear systems by Cholesky decomposition` |
| `docs` | documentation | `docs: add CLAUDE.md with working conventions for this repo` |
| `test`, `ci`, `style` | tests, CI, formatting | `style: apply ruff lint and format …` |

The part in brackets (`solver`) is the **scope**: which part of the code. The
body explains *why*. The diff already shows *what*, but not the reasoning.

### The changelog

`CHANGELOG.md` lists changes for people, in the
[Keep a Changelog](https://keepachangelog.com) format. New entries go under
`[Unreleased]`; when a version is released they move under its number.
Version numbers follow [Semantic Versioning](https://semver.org):
MAJOR.MINOR.PATCH, where a MAJOR change breaks existing use.

### Stacked pull requests

The solver work was done as a chain of PRs, each building on the one before:

```
main ← #1 slant-range solver
         ← #2 error ellipse
              ← #3 straight-track fix + geometry warnings
                   ← #4 depth fitting
                        ← #5 sound speed
                             ← #6 this guide
                                  ← #8 shared test cases
                                       ← #9 offline map, app on the new solver
```

Each PR's *base* is the previous PR's branch, so each shows only its own new
commits and can be reviewed on its own. Merge them **in order**, starting
with #1. After a PR is merged and its branch deleted, GitHub moves the next
PR's base to `main` automatically.

#7 (roadmap notes: offline requirement and future ideas) is not in the
chain. It is based directly on `main` and can be merged at any time.

### Commands for following along

```bash
git log --oneline --graph --all     # the history, as a tree
git show <commit>                   # one commit: message and changes
git diff main...feat/solver-fit-depth   # everything a branch adds to main
gh pr list                          # open pull requests
gh pr view 3 --web                  # open PR #3 in the browser
```

Next: [Glossary](glossary.md)
