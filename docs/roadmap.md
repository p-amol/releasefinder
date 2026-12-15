# Roadmap

Findings from a review of the prototype method (December 2026), and the plan
that follows from them. The example survey (`testdata/example_equator.json`)
is used for the numbers.

## Status (2026-12-10)

- **Step 1, the new solver: done** (pull requests #1–#5, shared test cases
  #8).
- **Step 2, the app: done** (#9–#12). Every weakness listed below is fixed;
  each says where.
- **Step 3, the Android app: done.** An empty project that builds and
  runs (#19), geodesy in Kotlin (#20), the solver's `locate()` agreeing with
  Python on every `testdata/` case (#22), then the error ellipse and
  geometry warnings (#23): the whole solver is ported. Reading survey CSV
  files (#24), the Survey tab with the file picker (#26), and the Result
  tab (#27): the phone app locates the release. It has an icon (#28), a
  map (#29), and saves or shares the results as CSV (#30). CI builds,
  tests and Lints it on every Android pull request (3g).

The weaknesses are kept below as they were found, as the record of why the
code is the way it is.

## What the prototype gets right

On the example survey the ship surrounds the release, so the problem is well
posed: every starting guess converges to the same position, and there is a
single minimum. Realistic input errors move the answer by only 30–45 m:

| Input error | Shift in estimated position |
|---|---|
| Depth ±50 m | 31–36 m |
| All ranges 1% long (sound-speed error) | 43 m |
| One range 20 m off | 42 m |

The 365 m offset from the anchor-drop position is therefore most likely real
fall-back during descent, not solver error.

## Known weaknesses

### Method

1. **Fits horizontal distances, not the measured slant ranges.** Ranges taken
   nearly overhead are converted with `sqrt(slant² − depth²)`, which magnifies
   errors and fails outright when noise makes a slant range slightly shorter
   than the depth, rejecting the measurement that best constrains depth.
   **Done (#1):** `solver.locate()` fits the slant ranges themselves.
2. **Depth is per row, but belongs to the release.** It should be one value
   (water depth − release height above seabed − transducer depth), or solved
   for when there are 4 or more ranges.
   **Done:** #1 (one depth), #4 (`fit_depth=True`).
3. **Weak geometry is not detected.** With stations roughly in a line or all
   on one side there are two mirror-image solutions; starting from the
   nearest station can settle on the wrong one.
   **Done (#3):** the solver tries both sides of the track and reports the mirror
   image; `geometry_warnings()` flags one-sided and mirror-prone surveys.
4. **No quality measure.** MSE in km² is hard to read, and three ranges with
   two unknowns leave little redundancy. Needed: RMS misfit in metres, an
   error ellipse, and geometry warnings.
   **Done:** #1 (RMS misfit in metres), #2 (error ellipse), #3 (geometry
   warnings).
5. **Optimises in latitude/longitude degrees.** Breaks across ±180°
   longitude; unnecessary at a few-km scale.
   **Done (#1):** the solver works in metres in an exact local frame
   (`geodesy.py`), and is tested across ±180°.
6. **No sound-speed correction.** Deck units convert travel time with a
   nominal speed (usually 1500 m/s). With 4 or more ranges a scale factor can
   be fitted.
   **Done:** #5 (`fit_sound_speed=True`).

### App

7. Range circles on the maps use km/110 for both axes; a degree of longitude
   shrinks with latitude, so circles are too narrow east–west away from the
   equator (about 30% at 45°).
   **Done (#9):** the map is drawn in metres, so circles are round.
8. Bathymetry download failures happen at draw time, outside the `try`.
   **Done (#9):** bathymetry is gone, and a map that fails to draw no longer
   hides the results.
9. The "3D" view draws everything at z = 0.
   **Done (#12):** the release is drawn at its depth, in true proportions.
10. Invalid CSV rows are dropped without telling the user.
    **Done (#10):** each skipped row is listed with its line and the reason.
11. **Maps need the internet.** Cartopy downloads Natural Earth map data the
    first time it draws (ocean outline about 7 MB, bathymetry layers about
    21 MB). On a computer that has not drawn a map before, the standard map
    fails offline even with bathymetry off; the app then reports "Error in
    calculation" and loses the map and the CSV download. (Checked on
    2026-12-09 by drawing with an empty map-data folder and no network. The
    3-D Plotly view works offline.)
    **Done (#9):** Cartopy is removed; the map is drawn with Matplotlib alone and
    the tests check that nothing reaches the network.

### Survey guidance to surface in the app

- Survey radius of more than 1.5 × water depth (the example is about 0.4 ×).
- GPS antenna to transducer offset (tens of metres on many ships).
- Ship position should be taken at the moment of each ping.

**Done (#11):** a "Survey guidance" section in the app, and a note after the
calculation when the ships were mostly closer than 1.5 × the depth.

## Plan

**Requirement: everything must work offline.** At sea there is usually no
internet. Nothing may download data while the app runs: anything it needs
(map data included) is installed with it, or the feature degrades gracefully
without it. Installing the app before sailing may use the internet.

1. **New solver (Python)**: done.
   - Local east/north coordinates in metres around the station centroid.
   - Fit slant ranges directly: predicted range `sqrt(dx² + dy² + depth²)`.
   - Unknowns: east and north; also depth and a sound-speed factor when there
     are enough ranges.
   - Gauss–Newton / Levenberg–Marquardt, started from a closed-form linear
     estimate.
   - Report RMS misfit (m), error ellipse, geometry and mirror warnings.
   - Validate against the shared `testdata/` cases, adding synthetic cases
     with known truth.
2. **App fixes:** items 7–11 above, and survey guidance in the app: done.
3. **Android app (Kotlin)** in `android/`: port the solver (no libraries
   needed), offline plot on a latitude/longitude grid, system file picker and
   share for CSV, tests that run the same `testdata/` cases: done.

## Future ideas (not scheduled)

Ideas noted for later. They are not part of the plan above yet; each needs
more information before it can be designed.

### Tracking a rising mooring

If a mooring loses buoyancy and comes up slowly, the release is moving: it
rises and drifts with the current. The app should show which way it is
drifting, so the ship can be in position when it surfaces.

Notes:

- The solver's model would change from "a fixed point" to "a moving point":
  a starting position and depth, plus a horizontal drift velocity and a rise
  rate (for example, east₀, north₀, depth₀, v_east, v_north, v_up). That is
  the same least-squares method with more unknowns, so it fits the
  Levenberg–Marquardt solver as it is (with constant velocity; more
  complicated motion would need more unknowns).
- Every ping would need its **time** as well as the ship's position, so the
  input format gains a time column.
- Six unknowns need well over six ranges, taken from different directions
  over time: the ship should keep moving around the release.
- Output: the drift direction and speed with their uncertainties, and an
  estimate of where and when it reaches the surface (depth 0).
- **Waiting for field data** (December 2026): how fast ranges can be taken and
  how the mooring really moves decide the design. The
  [cruise log sheet](cruise-log/README.md) lists what to record.
- Known from the field: the deck unit still gets ranges after the release,
  so a mooring can be followed while it rises and drifts.
- Known from the field: the buoy has been sighted 500–700 m (estimated by
  eye) from the ship, which stood at the deployment position, after 5–10
  minutes of searching with binoculars. The release had landed perhaps
  300–400 m from there; drift, in an unknown direction, is the likely rest.
  Going to the computed fix instead brought the buoy up closer to the ship.
  The aim is to get within sight of the buoy, not metre accuracy.
- To check: whether the release model used can report its own depth or
  tilt acoustically. If so, that removes unknowns and helps a lot.
- **Recommended course to the pick-up.** From the ship's current position
  (typed, or read from the GPS, see below) and the predicted surfacing point
  and time, the app should recommend a direction (bearing) for the ship to
  steer, with the distance, and the speed needed to arrive in time:
  - aim for where the buoy is predicted to be when the ship arrives, not
    where it is now, since it keeps drifting (an intercept course);
  - show the uncertainty of the surfacing point (an ellipse), so the ship
    knows how wide an area to watch;
  - suggest waiting at a safe distance rather than directly over the
    predicted point, since a mooring surfacing under the ship is a hazard;
  - update the recommendation as new ranges come in.
  This is advice for the bridge, not a navigation instruction: the
  master decides the approach (wind, sea state, traffic).

### Background maps for the PC version

The app's map (roadmap step 2) is drawn without any downloaded background,
so it cannot fail at sea. A coastline and bathymetry background could be
added to the PC version later, as long as it stays offline:

- ship the map data with the app (Natural Earth is public domain: ocean
  outline about 7 MB, bathymetry bands about 21 MB, land and coastline about
  2 MB), never download it while running;
- or show it only when it is already present, and draw the plain map when
  it is not.

Natural Earth is world-scale (about 1:10 million), so over a survey area of
a few kilometres its bathymetry is one or two flat colours and the
coastline only appears near land. A more detailed bathymetry grid (for
example GEBCO) would show more, at a larger size.

### Reading the ship's instruments directly (GPS, echo sounder)

Instead of typing positions and depths, the app would read them from the
ship's own computer system: the GPS position at the moment of each ping (see
"Survey guidance" above) and, if available, the echo-sounder depth.

Notes (to be confirmed with the ship's technicians):

- Many ships distribute GPS as **NMEA 0183** text messages (for example
  `$GPGGA` or `$GPRMC` lines with latitude, longitude and time), either on a
  serial port (RS-232/RS-422) or broadcast over the ship's network (UDP).
  Some use NMEA 2000 or a ship-wide data system instead.
- Questions to ask on board: which interface (serial port, or network
  address and port), the serial settings if serial, which message types
  are sent, which GPS antenna it is, and that antenna's offset from the
  transducer.
- If the deck unit can also send its ranges to a computer, both could be
  logged together automatically, with matching times.
- Desktop first: Python can read serial ports (`pyserial`) and network
  broadcasts (standard sockets), and parse NMEA (for example `pynmea2`). An
  Android phone could receive a network broadcast over the ship's Wi-Fi.

Echo sounder (if available):

- Echo sounders often send depth as NMEA sentences too (for example `$SDDPT`
  or `$SDDBT`, depth below the transducer), over the same kinds of serial or
  network connection; some multibeam systems use their own formats.
- The solver needs the depth of the release below the ship's transducer:
  water depth minus the release's height above the seafloor minus the
  transducer's depth. The app would take the water depth from the echo
  sounder and ask for the other two once.
- The depth under the ship changes as it moves, while the release sits at
  one spot. A depth logged when the ship is nearly overhead, or a log of
  depth along the track, would be more useful than a single reading.
- The echo sounder also assumes a sound speed. Recording which one ties in
  with the sound-speed factor in the solver (`fit_sound_speed`).
- Questions to ask on board: is the echo-sounder output available on the
  network or a serial port, which sentences, the transducer depth it reports
  depth below, and the sound speed it is set to.

### Seabed slope from echo soundings (looked into, not planned)

The idea was to fit a tilted plane to echo soundings from several ship
positions and let the release depth follow it, because on a slope the depth
where the release landed differs from the sounding at the anchor drop. It was
simulated with the real solver before building anything (December 2026), and
the gain is too small:

- **With ships all round at 1.5 times the depth, the slope does not matter.**
  On a 5° slope, taking the depth at the anchor drop moved the fix by 1 m at
  most (4744 m deep, landing 365 m away). A wrong depth pushes the fix
  outwards from every ship, and all round those pushes cancel. From one side
  they do not: 30 m.
- **A deep echo sounder's own error is as large as the slope's effect.** Much
  of it, mainly the assumed sound speed, is the same in every sounding: 1% is
  40 m at 4000 m. A plane averages random errors down but keeps a shared one.
- **Fitting the depth from the ranges does better without the sounder.** 95%
  position error, 4000 m deep, 5° slope, landing 300 m away, four ranges at
  1.5 times the depth, range errors 5 m, sounder errors 1% shared and 0.5%
  random (one standard deviation):

| Ships | Depth at the anchor | Plane from 5 soundings | Depth fitted from the ranges |
|---|---|---|---|
| 4 all round | 11 m | 11 m | 10 m |
| 3 on one side, 1 opposite | 27 m | 23 m | 11 m |
| 4 on one side (120°) | 83 m | 72 m | 27 m |

The simulation gave the ranges themselves no sound-speed error, and the
seabed was a perfect plane, which flatters the soundings. The sounder's depth
is still useful as a check on the fitted depth.
