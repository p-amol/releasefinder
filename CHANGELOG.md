# Changelog

All notable changes to `releasefinder` are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and version numbers follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Desktop app: the `releasefinder` command turns off Streamlit's usage
  statistics, which Streamlit otherwise sends from the browser when the
  computer is online.

## [0.3.2] - 2026-12-17

### Added

- A privacy policy for the Android app (`PRIVACY.md`), with a short version
  at the end of the Guide tab: the app collects no data and sends nothing to
  the developer.
- Both apps: the survey guidance says that a rough depth is enough when the
  depth is fitted from the ranges.

### Fixed

- Both apps: with "Fit the depth from the ranges" and a starting depth of
  only a metre or two, the fitted depth could come out negative, as if the
  release were above the sea surface.

## [0.3.1] - 2026-12-15

### Added

- Two pictures showing what to measure and enter: one of a deployment seen
  from the side, one of ranging from all round before a recovery. They are in
  the README and in the survey guidance of both apps, and work offline.
- Both apps: the survey guidance says when to take a range at a deployment
  (after the mooring has landed) and that it cannot find the mooring alone.

### Changed

- Android: the survey guidance has moved from the top of the Survey tab to
  its own Guide tab.

## [0.3.0] - 2026-12-15

### Added

- A cruise log sheet in `docs/cruise-log/`: what to record during a mooring
  recovery, with two blank CSV files. The one for ranges before the release
  opens in both apps; the one for after it does not, because ranges to a
  moving mooring would spoil the fix.

### Changed

- Both apps: "Fit the depth from the ranges" now works with three ranges
  (it needed four), so a survey of three ranges no longer depends on the
  echo-sounder depth. A new warning says that three ranges leave nothing to
  check the result with, and how to check it.

### Fixed

- Android: a misfit that rounds to zero is shown as 0.0, never -0.0.

## [0.2.0] - 2026-12-11

### Added

- Signed release builds of the Android app: `./gradlew assembleRelease`
  signs the APK with the team's own release key, read from
  `~/.gradle/gradle.properties` (never from the repository). Without the key
  the release APK is left unsigned, so CI is unchanged. Setup in
  `android/README.md`, background in guide chapter 21.

### Changed

- The Android release APK is shrunk with R8: about 1.3 MB instead of
  8.8 MB. Unused library code and resources are removed. Each build's
  `mapping.txt` turns crash reports back into real names (guide chapter 22).

## [0.1.1] - 2026-12-11

### Fixed

- Desktop app: an anchor-drop position typed in, then hidden by unticking
  "Anchor-drop position", came back empty when ticked again. It is now kept
  (and converted if the position format is switched meanwhile).

## [0.1.0] - 2026-12-11

### Added

- Python package `releasefinder` with the Streamlit app, imported from the
  earlier `trilateration/streamlit` prototype.
- Shared test case `testdata/example_equator.json` (from the original
  `lonlat.dat` survey) and a pytest suite that checks against it.
- CI workflow for lint and tests.
- `docs/roadmap.md` with the method review and development plan.
- `releasefinder.geodesy`: exact local east/north/up frame (WGS84, via ECEF),
  accurate to millimetres at any latitude and across the ±180° meridian.
- `releasefinder.solver.locate()`: fits measured slant ranges directly in the
  local frame (Levenberg-Marquardt from a closed-form first estimate). Ranges
  taken overhead, even slightly shorter than the depth, are now usable. Not yet
  used by the app.
- `Fix.error_ellipse(range_sigma_m, confidence=0.95)`: size and orientation
  of the region that contains the release with the given probability, from
  the position covariance `sigma² (JᵀJ)⁻¹`. Checked by Monte Carlo against
  synthetic surveys with known truth.
- `locate()` refines from both sides of the line through the ship positions
  and keeps the better fit; a distinct minimum on the other side is returned
  as `Fix.alternative`.
- `geometry_warnings(fix, range_sigma_m)`: warns when all ranges come from
  one side of the release, when the error ellipse is more than 3 times longer
  than it is wide, and when the mirror-image solution fits too nearly as well
  to rule out. `Fix.station_bearings_deg` gives the direction to each ship.
- `locate(..., fit_depth=True)` solves for the release depth as well, given
  4 or more ranges; `Fix.depth_sigma_m()` gives its uncertainty, and a
  `depth_poor` warning says when the layout cannot pin it down (95% interval
  wider than 2% of the depth).
- `locate(..., fit_sound_speed=True)` solves for a factor k (measured range =
  k × true distance) for a deck unit with the wrong sound speed, given one
  range more than there are unknowns; `Fix.sound_speed_factor` and
  `Fix.sound_speed_sigma()` report it, and a `sound_speed_poor` warning says
  when the layout cannot pin it down.
- `docs/guide/`: a guide to the code for readers new to the methods: the
  problem, coordinates, the prototype, least squares, the solver function by
  function, uncertainty, geometry warnings, depth and sound speed, the app,
  tests and tooling, with figures drawn from the real code.
- Shared test cases now check the new solver: `expected` holds its results,
  and six synthetic surveys with known truth (surrounded, one-sided, straight
  track, across ±180°, depth fitted, sound speed fitted) are made by
  `testdata/make_synthetic.py`. The format is described in
  `testdata/README.md`.

- Survey guidance in the app: a "Survey guidance" section (survey radius,
  surrounding the release, a range from overhead, GPS antenna offset, position
  at the ping time, range error), and a note after the calculation when the
  ships were mostly closer than 1.5 × the depth, with how much that
  magnified the range errors.

- The tables, the map and the 3-D view carry a short description for screen
  readers (`alt=`), saying what each shows: for example where the range
  circles cross, or the largest misfit.

- `android/`: an empty Kotlin Android project (Gradle 9.9.3 wrapper with a
  pinned checksum, Android Gradle Plugin 9.5.3, Kotlin 2.5.0, Jetpack
  Compose) that builds and shows the app's name, for Android 8.0 and later.
  It has no internet permission. Guide chapter 12 explains every file.
- `android/core`: the geodesy (WGS84 local east/north/up frame) ported to
  plain Kotlin, with the Python tests ported to JUnit, including distances
  checked against exact geodesics across the ±180° meridian. Guide
  chapter 13 explains the Kotlin side by side with the Python.
- `android/core`: the solver's `locate()` in Kotlin (first estimates,
  Levenberg-Marquardt, mirror-image search, depth and sound-speed fitting,
  covariance), without libraries. It matches the Python solver on every
  `testdata/` case (to about 0.05 mm, the precision the cases are stored
  with); the solver tests are ported to JUnit. Guide chapter 14.
- `android/core`: the error ellipse (`Fix.errorEllipse`) and the depth and
  sound-speed uncertainties (`depthSigmaM`, `soundSpeedSigma`) in Kotlin,
  with the Python Monte Carlo tests that check them against known truth.
- `android/core`: `geometryWarnings()` in Kotlin, with the same codes as
  Python; the shared cases now check that both warn about the same surveys.
  Numbers in the messages always use a decimal point, whatever the phone's
  language.
- `android/core`: reading survey CSV files (`readSurveyCsv`), a port of the
  Streamlit app's table checks with the same messages, line numbers and
  example survey, and a small CSV reader of its own (quoted fields, Windows
  line ends, Excel's byte-order mark). Guide chapter 15.
- Android app: a **Survey** tab, opening with the example survey. Ship rows
  can be typed, added and deleted, and a CSV file opened with the system
  file picker (no storage permission); depth, options and anchor position
  as in the Streamlit app, with its messages. What is typed survives the
  phone turning and Android closing the app in the background. A **Result**
  tab follows in the next step. Guide chapter 16.
- Android app: a **Result** tab with the release position for the survey as
  it is now (copyable), depth, RMS misfit, anchor distance, error ellipse,
  geometry warnings, advice and per-ship misfits, as in the Streamlit app;
  an incomplete survey lists what to fix. A Locate button on the Survey tab,
  and the survey guidance at its top. Guide chapter 17.
- Android app: an icon (a release on the seafloor sending sound rings up),
  as an adaptive icon with a monochrome layer for themed icons.
- Android app: a map on the Result tab, as in the Streamlit app: ships and
  their range circles, the fix, the mirror-image fit and the anchor drop on
  a grid of round degrees, with a legend and the error ellipse enlarged.
  Drawn from the survey alone, so it works offline. Guide chapter 18.
- Android app: Save CSV and Share CSV on the Result tab. The file has the
  Streamlit app's export columns; saving uses Android's "save as" picker
  (offline, no permission), sharing the Share sheet with a one-line summary
  as the message. Guide chapter 19.
- CI workflow for the Android app (`android.yml`): builds it, runs the unit
  tests (every `testdata/` case included) and Lint on every pull request
  that touches `android/` or `testdata/`, and keeps the debug APK to
  download.

- Positions can be entered in degrees and minutes as well as decimal
  degrees, in the same cell: `12 34.567` (a space between degrees and
  minutes; minus for south and west) or `12.576117`. In the Streamlit app's
  table, in CSV files and for the anchor drop; files keep their text as
  written, and the result is shown in both formats. Shared test file
  `testdata/example_equator_degmin.csv`.
- The same in the Android app: the ship table, CSV files and the anchor
  fields take both formats (typed with the number keypad's space and minus
  keys), and the latitude and longitude cards show degrees and minutes too.
  Guide chapter 15.
- A **Positions in** switch in both apps: decimal degrees, or degrees and
  minutes typed in separate fields with an N/S and E/W choice, so no
  position needs a space or a minus key (some phone keypads have neither).
  Switching converts the table and the anchor-drop position; a file whose
  positions are all in degrees and minutes opens in that format; new rows
  start on the last row's hemisphere. Switching can change the last decimal
  digit of a position (at most 0.1 m), listed under Known issues in the
  README. Guide chapter 20.

### Changed

- Android builds run on JDK 25, pinned in
  `android/gradle/gradle-daemon-jvm.properties` and downloaded once by
  Gradle if missing, so `./gradlew` no longer needs `JAVA_HOME` set.

- The app needs Streamlit 1.65 or later (for those descriptions), and no
  longer uses the deprecated `use_container_width`.

- The app uses the new solver: one release depth (optionally fitted)
  instead of a depth per row, an optional sound-speed factor, and results in
  metres with the 95% error ellipse, geometry warnings and per-ship misfits.
  CSV files with the old per-row `Depth (km)` column still load.
- The app's map is drawn offline with Matplotlib alone, in true proportions
  (range circles are round at any latitude), and shows the error ellipse and
  any mirror-image fit.
- The 3-D view shows the release at its depth below the fix, with the slant
  range from each ship down to it and each range's circle at the release
  depth. It is drawn in true proportions in kilometres, in the solver's local
  frame, instead of in degrees with everything at the surface.

### Removed

- Cartopy and the bathymetry map background, which downloaded map data at
  run time and failed offline. A bundled background is a future idea.

### Fixed

- A CSV row with an infinite value (`inf`, which pandas reads as a number)
  was kept, and an infinite slant range then reached the solver. Such rows
  are now skipped as "not a number".
- A map that fails to draw no longer hides the results and the CSV export.
- CSV rows that cannot be used are no longer dropped silently: the app lists
  each one by its line in the file with the reason (empty, not a number,
  outside the globe, range not positive), and says so when no row is usable
  instead of quietly keeping the example data. Incomplete rows in the table
  are listed too.
- `locate()` returned a position thousands of kilometres away when the ship
  positions lay on a straight line. It now finds the release and its mirror
  image across the track, which fit equally well.
- The app crashed (the Python process stopped with a segmentation fault) on
  the next interaction after a calculation, for example when switching to
  the 3-D view, with pyarrow 25.0.0 installed. That release is now excluded
  (`pyarrow!=25.0.0`); a test runs the app in a fresh process to catch such
  crashes.

[Unreleased]: https://github.com/p-amol/releasefinder/compare/v0.3.2...HEAD
[0.3.2]: https://github.com/p-amol/releasefinder/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/p-amol/releasefinder/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/p-amol/releasefinder/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/p-amol/releasefinder/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/p-amol/releasefinder/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/p-amol/releasefinder/releases/tag/v0.1.0
