# Glossary

Each entry gives the chapter that explains it.

| Term | Meaning | Chapter |
|---|---|---|
| **Acoustic release** | Device between a mooring and its anchor that lets go on an acoustic command, and can reply to pings | 1 |
| **Alternative** (`Fix.alternative`) | The best fit on the other side of the ship track, when it is a different position | 7 |
| **Antimeridian** | The ±180° longitude line, where longitude numbers jump | 2 |
| **Azimuth / bearing** | Direction in degrees clockwise from north | 6, 7 |
| **Cholesky decomposition** | Writing a symmetric positive-definite matrix as L Lᵀ with L lower-triangular, to solve linear equations simply | 5 |
| **Converged** | The solver stopped because its next step was negligible (< 0.1 mm), not because it ran out of tries | 4, 5 |
| **Cost** | Sum of squared residuals; the number the solver makes as small as possible | 4 |
| **Covariance matrix** | Table describing the spread of the unknowns: variances on the diagonal, how pairs vary together off it | 6 |
| **Deck unit** | Shipboard box that sends pings and converts travel time to range using an assumed sound speed | 1, 8 |
| **Depth (d)** | Vertical distance from transducer to release | 1, 8 |
| **ECEF** | Earth-centred, Earth-fixed x, y, z coordinates in metres | 2 |
| **Eigenvalue / eigenvector** | For a covariance: the amount of spread, and the direction, along the ellipse's axes | 6 |
| **ENU** | Local east, north, up coordinates in metres around a chosen origin | 2 |
| **Error ellipse** | Region containing the true position with a given probability (95% by default) | 6 |
| **First estimate** | Starting point computed directly from the data by the linear (differencing) trick | 5 |
| **Fix** | The solver's result: position, depth, residuals, covariance, … | 5 |
| **Gauss–Newton** | Repeatedly linearise the model and solve the linear least-squares problem for a step | 4 |
| **Geometry warning** | Coded advice about a weak survey layout (`mirror`, `elongated`, `one_sided`, `depth_poor`, `sound_speed_poor`) | 7 |
| **Haversine formula** | Great-circle distance on a sphere, accurate for short distances; used by the prototype | 3 |
| **Horizontal distance (h)** | Distance along the surface from the ship to the point above the release | 1, 3 |
| **Jacobian (J)** | Table of slopes: how each predicted range changes per unit change of each unknown | 4, 5 |
| **Least squares** | Choosing the answer that minimises the sum of squared residuals | 4 |
| **Levenberg–Marquardt (LM)** | Gauss–Newton with damping that shortens steps when they fail | 4, 5 |
| **Linter** | Tool that reads code and flags likely mistakes (here: ruff) | 11 |
| **Monte Carlo test** | Checking a probability claim by simulating many random cases and counting | 6, 10 |
| **Mirror image** | The reflection of the release across the ship track: equally consistent with ranges from ships in a line | 7 |
| **Normal equations** | (JᵀJ) Δ = Jᵀr: the equations for the best linear step | 4 |
| **Principal axes** | The directions in which a set of points is most and least spread out | 5 |
| **Regression value** | An expected result recorded from the code itself; catches changes, not mistakes | 10 |
| **Residual** | Measured range minus predicted range | 4 |
| **RMS misfit** (`rms_m`) | Root-mean-square of the residuals: the typical misfit in metres | 5, 6 |
| **Shared test case** | A survey in `testdata/` with its expected result, checked by both the Python and the Kotlin tests | 10 |
| **σ (sigma)** | Standard deviation; here, the typical random error of one range | 6 |
| **Slant range (S)** | Straight-line distance from transducer to release, as measured | 1 |
| **Sound-speed factor (k)** | Measured range ÷ true distance; corrects a wrong assumed sound speed | 8 |
| **Stacked pull requests** | A chain of PRs, each based on the previous one's branch | 11 |
| **Synthetic survey** | Invented survey with a known true answer, for testing | 10 |
| **Transducer** | The ship's underwater loudspeaker and microphone | 1 |
| **WGS84** | The standard Earth ellipsoid that GPS positions refer to | 2 |
