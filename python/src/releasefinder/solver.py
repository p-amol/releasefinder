"""
Locate a release on the seafloor from ship slant ranges.

The measurement model
---------------------
The ship's transducer at position s_i (east, north, up in metres, from
``geodesy.LocalFrame``) measures the slant range S_i to the release at
position r. The model predicts

    rho_i(r) = |s_i - r|          (straight-line 3D distance)

and the solver finds the r that minimises the sum of squared residuals

    sum_i (S_i - rho_i(r))**2.

Fitting the *measured* quantity (the slant range) directly, rather than first
converting it to a horizontal distance with sqrt(S**2 - depth**2), keeps
measurement errors at their true size. The conversion magnifies errors for
ranges taken nearly overhead and fails outright when noise makes a slant range
slightly shorter than the depth.

The unknowns are the release's east and north position; its depth below the
sea surface is given.

The method
----------
1. A first estimate from a closed-form linear solution (no starting guess).
2. Levenberg-Marquardt refinement: Gauss-Newton steps (linearise, solve a
   small least-squares problem, repeat), with damping that shortens a step
   whenever it fails to reduce the misfit.

Only small linear solves are needed, so this ports directly to other
languages without a numerical library.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from releasefinder.geodesy import WGS84_A, LocalFrame

MIN_STATIONS = 3


@dataclass(frozen=True)
class ErrorEllipse:
    """
    Region that contains the true release position with a given probability.

    ``azimuth_deg`` is the direction of the long axis, clockwise from north,
    between 0 and 180 (an axis has no front or back).
    """

    semi_major_m: float
    semi_minor_m: float
    azimuth_deg: float
    confidence: float


@dataclass(frozen=True)
class Fix:
    """The solver's result."""

    lat: float
    lon: float
    depth_m: float
    residuals_m: np.ndarray  # measured minus predicted slant range, per station
    iterations: int
    converged: bool
    # Covariance of (east, north) in m^2 per m^2 of range variance: multiply
    # by sigma**2 for ranges with random errors of sigma metres.
    covariance: np.ndarray

    @property
    def rms_m(self) -> float:
        """Root-mean-square misfit between measured and predicted ranges."""
        return float(np.sqrt(np.mean(self.residuals_m**2)))

    def error_ellipse(
        self, range_sigma_m: float, confidence: float = 0.95
    ) -> ErrorEllipse:
        """
        Error ellipse of the position for ranges with random errors of
        ``range_sigma_m`` (one standard deviation).

        The position error is approximately Gaussian with covariance
        C = sigma**2 * covariance. Points d with d^T C^-1 d <= k**2 form an
        ellipse whose semi-axes are k * sqrt(eigenvalues of C). For two
        dimensions d^T C^-1 d follows a chi-squared distribution with two
        degrees of freedom, P(<= k**2) = 1 - exp(-k**2 / 2), so
        k = sqrt(-2 ln(1 - confidence)): 2.45 for 95%.

        Only random range errors are covered: a wrong depth or sound speed
        shifts the position by an amount the ellipse does not include.
        """
        if not 0 < confidence < 1:
            raise ValueError("confidence must be between 0 and 1")
        k = math.sqrt(-2 * math.log(1 - confidence))
        if not np.all(np.isfinite(self.covariance)):
            return ErrorEllipse(math.inf, math.inf, math.nan, confidence)
        (a, b), (_, c) = self.covariance * range_sigma_m**2
        # Eigenvalues of the symmetric 2x2 matrix [[a, b], [b, c]].
        mean = (a + c) / 2
        spread = math.hypot((a - c) / 2, b)
        major, minor = mean + spread, max(mean - spread, 0.0)
        # Direction of the major axis: angle from east, anticlockwise, is
        # atan2(2b, a - c) / 2; azimuth is measured from north, clockwise.
        from_east = math.degrees(math.atan2(2 * b, a - c)) / 2
        return ErrorEllipse(
            semi_major_m=k * math.sqrt(major),
            semi_minor_m=k * math.sqrt(minor),
            azimuth_deg=(90 - from_east) % 180,
            confidence=confidence,
        )


def _release_position(east: float, north: float, depth_m: float) -> np.ndarray:
    """
    ENU position of a release ``depth_m`` below the sea surface at (east, north).

    The ENU frame is a flat plane touching the Earth at its origin, so the sea
    surface drops below it with distance d from the origin, by about
    d**2 / (2 R): about 0.3 m at 2 km and 2 m at 5 km.
    """
    drop = (east**2 + north**2) / (2 * WGS84_A)
    return np.array([east, north, -drop - depth_m])


def _predicted_ranges(ships: np.ndarray, east: float, north: float, depth_m: float):
    """Predicted slant ranges and their derivatives with respect to (east, north)."""
    diff = _release_position(east, north, depth_m) - ships  # (n, 3)
    rho = np.linalg.norm(diff, axis=1)
    # Chain rule: d(rho)/d(east) = diff . d(release)/d(east) / rho, where
    # d(release)/d(east) = (1, 0, -east/R) because of the surface drop (and
    # likewise for north). The drop term is tiny, but it must be included: if
    # the slopes are even slightly wrong, the iteration's idea of "the
    # minimum" disagrees with the true one and it keeps proposing sub-mm
    # steps that never improve the fit.
    up_slope = -np.array([east, north]) / WGS84_A
    jacobian = (diff[:, :2] + diff[:, 2:3] * up_slope) / rho[:, None]
    return rho, jacobian


def _linear_first_estimate(ships: np.ndarray, ranges: np.ndarray) -> np.ndarray:
    """
    Closed-form estimate of (east, north) from differences of squared ranges.

    For each station, |s_i - r|**2 = S_i**2. Subtracting the average of these
    equations cancels every term quadratic in r, including the unknown depth,
    leaving equations linear in r's east and north:

        2 (s_i - mean(s)) . r = (|s_i|**2 - mean |s|**2) - (S_i**2 - mean S**2)

    (ignoring the small differences in ship height). Solved by linear least
    squares. If the stations are in a line the equations do not determine the
    position; fall back to the middle of the stations.
    """
    horiz = ships[:, :2]
    a = 2 * (horiz - horiz.mean(axis=0))
    sq = np.sum(horiz**2, axis=1)
    b = (sq - sq.mean()) - (ranges**2 - np.mean(ranges**2))
    solution, _, rank, _ = np.linalg.lstsq(a, b, rcond=None)
    if rank < 2:
        return horiz.mean(axis=0)
    return solution


def locate(
    lats,
    lons,
    slant_ranges_m,
    depth_m: float,
    *,
    max_iterations: int = 100,
    tolerance_m: float = 1e-4,
) -> Fix:
    """
    Find the release position that best fits the measured slant ranges.

    Args:
        lats, lons: Ship (transducer) positions in decimal degrees.
        slant_ranges_m: Measured slant range from each position, in metres.
        depth_m: Depth of the release below the transducer, in metres.
        max_iterations: Give up after this many refinement steps.
        tolerance_m: Stop when a step moves the estimate less than this.

    Returns:
        A ``Fix`` with the position, the per-station residuals, how the
        iteration ended and the position's covariance (see
        ``Fix.error_ellipse``).
    """
    lats, lons = list(lats), list(lons)
    ranges = np.asarray(slant_ranges_m, dtype=float)
    if not len(lats) == len(lons) == len(ranges):
        raise ValueError("lats, lons and slant_ranges_m must have the same length")
    if len(ranges) < MIN_STATIONS:
        raise ValueError(f"need at least {MIN_STATIONS} ranges, got {len(ranges)}")

    frame = LocalFrame.centred_on(lats, lons)
    ships = np.array(
        [frame.to_local(lat, lon) for lat, lon in zip(lats, lons, strict=True)]
    )

    p = _linear_first_estimate(ships, ranges)

    def misfit(p):
        rho, jac = _predicted_ranges(ships, p[0], p[1], depth_m)
        residuals = ranges - rho
        return residuals, jac, float(residuals @ residuals)

    residuals, jac, cost = misfit(p)
    damping = 1e-3
    converged = False
    iterations = 0
    while iterations < max_iterations:
        iterations += 1
        # Gauss-Newton: linearise rho around p and solve for the step that
        # best removes the residuals:  (J^T J) step = J^T residuals.
        # Levenberg-Marquardt adds damping to the diagonal: small damping is
        # a full Gauss-Newton step, large damping a short, cautious one.
        jtj = jac.T @ jac
        step = np.linalg.solve(jtj + damping * np.diag(np.diag(jtj)), jac.T @ residuals)
        if np.linalg.norm(step) < tolerance_m:
            # The best step is negligible: we are at the minimum. (Checking
            # before trying the step matters: at the minimum, rounding makes
            # tiny steps look "not better", and rejecting them would only
            # inflate the damping for no gain.)
            converged = True
            break
        trial = misfit(p + step)
        if trial[2] < cost:  # better: accept, and trust the linearisation more
            p = p + step
            residuals, jac, cost = trial
            damping = max(damping / 10, 1e-12)
        else:  # worse: reject, and take a shorter step next time
            damping *= 10

    release = _release_position(p[0], p[1], depth_m)
    lat, lon, height = frame.to_geographic(*release)
    return Fix(
        lat=lat,
        lon=lon,
        depth_m=-height,
        residuals_m=residuals,
        iterations=iterations,
        converged=converged,
        covariance=_inverse_2x2(jac.T @ jac),
    )


def _inverse_2x2(m: np.ndarray) -> np.ndarray:
    """
    Inverse of a symmetric 2x2 matrix, written out so it ports directly.

    Linearising around the solution, a small change dS in the ranges moves
    the position by (J^T J)^-1 J^T dS. If the range errors are independent
    with variance sigma**2, the position's covariance is therefore
    sigma**2 (J^T J)^-1. A singular J^T J (all stations on one line through
    the release) leaves a direction unconstrained: infinite variance.
    """
    (a, b), (_, c) = m
    det = a * c - b * b
    if det <= 1e-12 * (a * c):
        return np.full((2, 2), math.inf)
    return np.array([[c, -b], [-b, a]]) / det
