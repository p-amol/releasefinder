# Roadmap

Findings from a review of the prototype method (December 2026), and the plan
that follows from them. The example survey (`testdata/example_equator.json`)
is used for the numbers.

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
2. **Depth is per row, but belongs to the release.** It should be one value
   (water depth − release height above seabed − transducer depth), or solved
   for when there are 4 or more ranges.
3. **Weak geometry is not detected.** With stations roughly in a line or all
   on one side there are two mirror-image solutions; starting from the
   nearest station can settle on the wrong one.
4. **No quality measure.** MSE in km² is hard to read, and three ranges with
   two unknowns leave little redundancy. Needed: RMS misfit in metres, an
   error ellipse, and geometry warnings.
5. **Optimises in latitude/longitude degrees.** Breaks across ±180°
   longitude; unnecessary at a few-km scale.
6. **No sound-speed correction.** Deck units convert travel time with a
   nominal speed (usually 1500 m/s). With 4 or more ranges a scale factor can
   be fitted.

### App

7. Range circles on the maps use km/110 for both axes; a degree of longitude
   shrinks with latitude, so circles are too narrow east–west away from the
   equator (about 30% at 45°).
8. Bathymetry download failures happen at draw time, outside the `try`.
9. The "3D" view draws everything at z = 0.
10. Invalid CSV rows are dropped without telling the user.

### Survey guidance to surface in the app

- Survey radius of more than 1.5 × water depth (the example is about 0.4 ×).
- GPS antenna to transducer offset (tens of metres on many ships).
- Ship position should be taken at the moment of each ping.

## Plan

1. **New solver (Python)**
   - Local east/north coordinates in metres around the station centroid.
   - Fit slant ranges directly: predicted range `sqrt(dx² + dy² + depth²)`.
   - Unknowns: east and north; also depth and a sound-speed factor when there
     are enough ranges.
   - Gauss–Newton / Levenberg–Marquardt, started from a closed-form linear
     estimate.
   - Report RMS misfit (m), error ellipse, geometry and mirror warnings.
   - Validate against the shared `testdata/` cases, adding synthetic cases
     with known truth.
2. **App fixes:** items 7–10 above, and survey guidance in the app.
3. **Android app (Kotlin)** in `android/`: port the solver (no libraries
   needed), offline plot on a latitude/longitude grid, system file picker and
   share for CSV, tests that run the same `testdata/` cases.
