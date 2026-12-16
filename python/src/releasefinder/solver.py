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

The unknowns are the release's east and north position. Its depth below the
transducer is given, or can be solved for too, as can a sound-speed factor k
(measured range = k * true distance, four or more ranges).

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
# The solver's unknowns, in order. East and north are always solved for;
# depth and the sound-speed factor optionally (see ``ranges_needed``).
PARAMETERS = ("east", "north", "depth", "sound_speed")


def ranges_needed(fit_depth: bool = False, fit_sound_speed: bool = False) -> int:
    """
    The fewest ranges ``locate`` accepts with these options.

    Normally one more than there are unknowns, so that the misfit can show
    whether the ranges agree. Fitting depth alone is the exception: three
    ranges for three unknowns. That leaves nothing to check the fit with (see
    the "no_spare" warning), but when only three ranges could be taken it is
    better than relying on a poor depth, which can move the fix much further.
    """
    unknowns = 2 + fit_depth + fit_sound_speed
    return max(MIN_STATIONS, unknowns + fit_sound_speed)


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
    # Covariance of the fitted unknowns, in the order of ``parameters``, per
    # m^2 of range variance: multiply by sigma**2 for ranges with random
    # errors of sigma metres. Units are m^2, except for the sound-speed
    # factor, which has no units.
    covariance: np.ndarray
    # Direction from the release to each station, clockwise from north.
    station_bearings_deg: tuple[float, ...]
    # The best fit on the other side of the line through the stations, if
    # that is a different position (see ``locate``).
    alternative: Fix | None = None
    # Which unknowns were fitted, in the order of PARAMETERS.
    parameters: tuple[str, ...] = ("east", "north")
    # Measured range / true distance (1 if not fitted). The deck unit's
    # assumed sound speed divided by this is the true mean sound speed.
    sound_speed_factor: float = 1.0

    @property
    def rms_m(self) -> float:
        """Root-mean-square misfit between measured and predicted ranges."""
        return float(np.sqrt(np.mean(self.residuals_m**2)))

    @property
    def depth_fitted(self) -> bool:
        """Whether depth was solved for (``locate(..., fit_depth=True)``)."""
        return "depth" in self.parameters

    @property
    def sound_speed_fitted(self) -> bool:
        """Whether the sound-speed factor was solved for."""
        return "sound_speed" in self.parameters

    def _sigma(self, name: str, range_sigma_m: float) -> float:
        if name not in self.parameters:
            raise ValueError(f"{name.replace('_', ' ')} was given, not fitted")
        i = self.parameters.index(name)
        return range_sigma_m * math.sqrt(self.covariance[i, i])

    def depth_sigma_m(self, range_sigma_m: float) -> float:
        """
        Standard deviation of the fitted depth for ranges with random errors
        of ``range_sigma_m`` (multiply by 1.96 for a 95% interval).
        """
        return self._sigma("depth", range_sigma_m)

    def sound_speed_sigma(self, range_sigma_m: float) -> float:
        """
        Standard deviation of the fitted sound-speed factor for ranges with
        random errors of ``range_sigma_m`` (a fraction: 0.001 is 0.1%).
        """
        return self._sigma("sound_speed", range_sigma_m)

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
        shifts the position by an amount the ellipse does not include. (A
        fitted depth's uncertainty is included: the east/north block of the
        covariance is their uncertainty whatever the depth turns out to be.)
        """
        if not 0 < confidence < 1:
            raise ValueError("confidence must be between 0 and 1")
        k = math.sqrt(-2 * math.log(1 - confidence))
        horizontal = self.covariance[:2, :2]
        if not np.all(np.isfinite(horizontal)):
            return ErrorEllipse(math.inf, math.inf, math.nan, confidence)
        (a, b), (_, c) = horizontal * range_sigma_m**2
        major, minor, from_east = _symmetric_2x2_eigen(a, b, c)
        return ErrorEllipse(
            semi_major_m=k * math.sqrt(major),
            semi_minor_m=k * math.sqrt(minor),
            # from_east is anticlockwise from east; azimuth is clockwise
            # from north.
            azimuth_deg=(90 - math.degrees(from_east)) % 180,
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


def _predicted_ranges(ships, east: float, north: float, depth_m: float, scale: float):
    """
    Predicted slant ranges, scale * |ship - release|, and their derivatives
    with respect to (east, north, depth, scale): an (n, 4) Jacobian.
    """
    diff = _release_position(east, north, depth_m) - ships  # (n, 3)
    rho = np.linalg.norm(diff, axis=1)
    # Chain rule: d(rho)/d(east) = diff . d(release)/d(east) / rho, where
    # d(release)/d(east) = (1, 0, -east/R) because of the surface drop (and
    # likewise for north). The drop term is tiny, but it must be included: if
    # the slopes are even slightly wrong, the iteration's idea of "the
    # minimum" disagrees with the true one and it keeps proposing sub-mm
    # steps that never improve the fit.
    up_slope = -np.array([east, north]) / WGS84_A
    horizontal = (diff[:, :2] + diff[:, 2:3] * up_slope) / rho[:, None]
    # Deeper moves the release down: d(release)/d(depth) = (0, 0, -1).
    vertical = -diff[:, 2:3] / rho[:, None]
    # A measured range is the true distance times the sound-speed factor.
    return scale * rho, np.hstack([scale * horizontal, scale * vertical, rho[:, None]])


# Stations whose spread across their main axis is less than this fraction of
# their spread along it are treated as lying in a line.
LINE_RATIO = 0.05
# Two refinements that end closer than this have found the same minimum.
SAME_MINIMUM_M = 1.0


def _symmetric_2x2_eigen(a: float, b: float, c: float):
    """
    Eigen-decomposition of the symmetric matrix [[a, b], [b, c]].

    Returns (larger eigenvalue, smaller eigenvalue, angle of the larger one's
    eigenvector, in radians anticlockwise from the first axis). Written out
    in closed form so it ports without a numerical library.
    """
    mean = (a + c) / 2
    spread = math.hypot((a - c) / 2, b)
    return mean + spread, max(mean - spread, 0.0), math.atan2(2 * b, a - c) / 2


def _station_axes(horiz: np.ndarray):
    """
    Centre and principal axes of the stations' horizontal positions.

    Returns (centre, along, across, along_sd, across_sd): ``along`` is the
    unit vector in the direction the stations are most spread out, ``across``
    is perpendicular to it, and the sd values are the RMS spreads along each.
    """
    centre = horiz.mean(axis=0)
    d = horiz - centre
    big, small, angle = _symmetric_2x2_eigen(
        float(np.mean(d[:, 0] ** 2)),
        float(np.mean(d[:, 0] * d[:, 1])),
        float(np.mean(d[:, 1] ** 2)),
    )
    along = np.array([math.cos(angle), math.sin(angle)])
    across = np.array([-along[1], along[0]])
    return centre, along, across, math.sqrt(big), math.sqrt(small)


def _first_estimates(ships: np.ndarray, ranges: np.ndarray, depth_m: float):
    """
    Two closed-form starting points for the refinement: one on each side of
    the line through the stations.

    For each station, |s_i - r|**2 = S_i**2. Subtracting the average of these
    equations cancels every term quadratic in r, including the unknown depth,
    leaving equations linear in r's east and north:

        2 (s_i - mean(s)) . r = (|s_i|**2 - mean |s|**2) - (S_i**2 - mean S**2)

    (ignoring the small differences in ship height), solved by linear least
    squares.

    If the stations lie in a line those equations only fix the position
    *along* the line: the ranges cannot tell which side of the line the
    release is on, and solving them anyway amplifies rounding errors into
    nonsense. Then, with t_i the stations' positions along the line and the
    release at alpha along and beta across, the ranges give
    (t_i - alpha)**2 + beta**2 + depth**2 = S_i**2, so

        alpha from the same differencing as above, in one dimension, and
        beta**2 = mean(S_i**2 - depth**2 - (t_i - alpha)**2).

    The second start is the first reflected across the line: near-linear
    station layouts have a second, mirror-image minimum there.
    """
    horiz = ships[:, :2]
    centre, along, across, along_sd, across_sd = _station_axes(horiz)
    sq_ranges = ranges**2 - np.mean(ranges**2)
    if across_sd < LINE_RATIO * along_sd:
        t = (horiz - centre) @ along  # mean(t) is 0
        alpha = float(np.sum(t * (t**2 - np.mean(t**2) - sq_ranges)) / (2 * t @ t))
        beta_sq = float(np.mean(ranges**2 - depth_m**2 - (t - alpha) ** 2))
        p = centre + alpha * along + math.sqrt(max(beta_sq, 0.0)) * across
    else:
        a = 2 * (horiz - centre)
        sq = np.sum(horiz**2, axis=1)
        p, *_ = np.linalg.lstsq(a, (sq - sq.mean()) - sq_ranges, rcond=None)
    offset = (p - centre) @ across
    return p, p - 2 * offset * across


@dataclass(frozen=True)
class _Solution:
    p: np.ndarray  # (east, north, depth, sound-speed factor)
    residuals: np.ndarray
    jacobian: np.ndarray
    cost: float  # sum of squared residuals
    iterations: int
    converged: bool


def _refine(ships, ranges, p, free, max_iterations, tolerance_m) -> _Solution:
    """
    Levenberg-Marquardt refinement from the start ``p`` = (east, north,
    depth, sound-speed factor). Only the unknowns at indices ``free`` are
    adjusted.
    """
    # To judge when a step is negligible, express it in metres of range: a
    # change dk in the sound-speed factor changes a range S by about S dk.
    metres_per_unit = np.array([1.0, 1.0, 1.0, float(np.mean(ranges))])[free]

    def full(step):
        out = np.zeros(len(PARAMETERS))
        out[free] = step
        return out

    def misfit(p):
        rho, jac = _predicted_ranges(ships, *p)
        jac = jac[:, free]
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
        step = _solve_spd(jtj + damping * np.diag(np.diag(jtj)), jac.T @ residuals)
        if step is None:
            break  # a direction with no information: cannot step
        if np.linalg.norm(step * metres_per_unit) < tolerance_m:
            # The best step is negligible: we are at the minimum. (Checking
            # before trying the step matters: at the minimum, rounding makes
            # tiny steps look "not better", and rejecting them would only
            # inflate the damping for no gain.)
            converged = True
            break
        trial = misfit(p + full(step))
        if trial[2] < cost:  # better: accept, and trust the linearisation more
            p = p + full(step)
            residuals, jac, cost = trial
            damping = max(damping / 10, 1e-12)
        else:  # worse: reject, and take a shorter step next time
            damping *= 10
    return _Solution(p, residuals, jac, cost, iterations, converged)


def locate(
    lats,
    lons,
    slant_ranges_m,
    depth_m: float,
    *,
    fit_depth: bool = False,
    fit_sound_speed: bool = False,
    max_iterations: int = 100,
    tolerance_m: float = 1e-4,
) -> Fix:
    """
    Find the release position that best fits the measured slant ranges.

    The fit is refined from a starting point on each side of the line through
    the stations, and the better result is returned. If the other side has a
    distinct minimum of its own, it is returned as ``Fix.alternative``: with
    the stations nearly in a line it can fit almost as well (see
    ``geometry_warnings``).

    Args:
        lats, lons: Ship (transducer) positions in decimal degrees.
        slant_ranges_m: Measured slant range from each position, in metres.
        depth_m: Depth of the release below the transducer, in metres. With
            ``fit_depth``, only a starting guess: the water depth will do.
        fit_depth: Solve for the depth as well. Three ranges are enough, but
            only a fourth can show that one of them is wrong. How well the
            ranges determine it depends on the layout: see
            ``Fix.depth_sigma_m``.
        fit_sound_speed: Solve for a factor k with measured range = k * true
            distance, for a deck unit whose assumed sound speed is off
            (needs at least 4 ranges, 5 with ``fit_depth``). With depth
            given, k also absorbs any error in that depth. With depth fitted
            too, the ships must be at a range of horizontal distances (some
            near overhead): from a single circle, deeper and slower look the
            same. See ``Fix.sound_speed_sigma``.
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
    free = [0, 1] + [2] * fit_depth + [3] * fit_sound_speed
    needed = ranges_needed(fit_depth, fit_sound_speed)
    if len(ranges) < needed:
        fitted = [PARAMETERS[i].replace("_", " ") for i in free[2:]]
        what = f" to fit {' and '.join(fitted)}" if fitted else ""
        raise ValueError(f"need at least {needed} ranges{what}, got {len(ranges)}")

    frame = LocalFrame.centred_on(lats, lons)
    ships = np.array(
        [frame.to_local(lat, lon) for lat, lon in zip(lats, lons, strict=True)]
    )

    def solve(start) -> _Solution:
        p = np.append(start, [depth_m, 1.0])
        s = _refine(ships, ranges, p, free, max_iterations, tolerance_m)
        if fit_depth and s.p[2] < 0:
            # A release as far above the ships as it is really below them has
            # almost the same ranges, and a very shallow guess can end there.
            # Turn it over and refine again.
            p = s.p * np.array([1.0, 1.0, -1.0, 1.0])
            s = _refine(ships, ranges, p, free, max_iterations, tolerance_m)
        return s

    best, other = sorted(
        (solve(start) for start in _first_estimates(ships, ranges, depth_m)),
        key=lambda s: s.cost,
    )

    def to_fix(s: _Solution, alternative: Fix | None = None) -> Fix:
        release = _release_position(*s.p[:3])
        lat, lon, height = frame.to_geographic(*release)
        return Fix(
            lat=lat,
            lon=lon,
            depth_m=-height,
            residuals_m=s.residuals,
            iterations=s.iterations,
            converged=s.converged,
            covariance=_inverse_spd(s.jacobian.T @ s.jacobian),
            station_bearings_deg=tuple(
                math.degrees(math.atan2(de, dn)) % 360
                for de, dn in ships[:, :2] - s.p[:2]
            ),
            alternative=alternative,
            parameters=tuple(PARAMETERS[i] for i in free),
            sound_speed_factor=float(s.p[3]),
        )

    distinct = np.linalg.norm(best.p[:2] - other.p[:2]) > SAME_MINIMUM_M
    return to_fix(best, to_fix(other) if distinct else None)


def _cholesky(m: np.ndarray) -> np.ndarray | None:
    """
    Cholesky factor of a symmetric positive-definite matrix: the lower
    triangular L with L L^T = m, or None if m is (numerically) singular.

    Column by column, m[j][j] = sum_k L[j][k]**2 gives the diagonal and
    m[i][j] = sum_k L[i][k] L[j][k] the entries below it. A pivot that is not
    clearly positive means a direction the data say nothing about.
    """
    n = len(m)
    factor = np.zeros((n, n))
    for j in range(n):
        pivot = m[j, j] - factor[j, :j] @ factor[j, :j]
        if not pivot > 1e-12 * m[j, j]:  # also catches zero and NaN
            return None
        factor[j, j] = math.sqrt(pivot)
        for i in range(j + 1, n):
            factor[i, j] = (m[i, j] - factor[i, :j] @ factor[j, :j]) / factor[j, j]
    return factor


def _solve_spd(m: np.ndarray, b: np.ndarray) -> np.ndarray | None:
    """
    Solve m x = b for symmetric positive-definite m, or None if m is singular.

    With m = L L^T, solve L y = b from the top down, then L^T x = y from the
    bottom up: each row has only one new unknown.
    """
    factor = _cholesky(m)
    if factor is None:
        return None
    n = len(b)
    y = np.zeros(n)
    for i in range(n):
        y[i] = (b[i] - factor[i, :i] @ y[:i]) / factor[i, i]
    x = np.zeros(n)
    for i in reversed(range(n)):
        x[i] = (y[i] - factor[i + 1 :, i] @ x[i + 1 :]) / factor[i, i]
    return x


def _inverse_spd(m: np.ndarray) -> np.ndarray:
    """
    Inverse of a symmetric positive-definite matrix, column by column.

    Linearising around the solution, a small change dS in the ranges moves
    the unknowns by (J^T J)^-1 J^T dS. If the range errors are independent
    with variance sigma**2, the unknowns' covariance is therefore
    sigma**2 (J^T J)^-1. A singular J^T J (for example all stations on one
    line through the release) leaves a direction unconstrained: infinite
    variance.
    """
    n = len(m)
    columns = [_solve_spd(m, np.eye(n)[k]) for k in range(n)]
    if any(c is None for c in columns):
        return np.full((n, n), math.inf)
    return np.column_stack(columns)


# --- Geometry warnings ---------------------------------------------------------

# Warn when the error ellipse is this many times longer than it is wide.
ELONGATION_LIMIT = 3.0
# Warn about the mirror-image solution when it fits worse by less than this,
# measured as delta = (SSR_other - SSR_best) / sigma**2 (SSR: sum of squared
# residuals). Noise e changes the difference mainly through 2 b.e, where b is
# the other side's noise-free misfit; its variance is 4 sigma**2 |b|**2, so
# the chance that noise alone makes the wrong side fit better is about
# Phi(-sqrt(delta) / 2). That is 1% at delta = 21.6.
MIRROR_MIN_DELTA = 21.6
# Warn about a fitted depth whose 95% interval is wider than this fraction of
# it. An echo-sounder depth is good to about 1-2% (it also assumes a sound
# speed), so a fitted depth less certain than that adds nothing.
DEPTH_RELATIVE_LIMIT = 0.02
# Warn about a fitted sound-speed factor whose 95% interval is wider than
# +-1%: the nominal 1500 m/s is usually within a couple of percent of the
# true mean sound speed, so a factor less certain than that adds little.
SOUND_SPEED_LIMIT = 0.01


@dataclass(frozen=True)
class GeometryWarning:
    """A weakness of the survey layout, with a stable code for programs."""

    # "mirror", "no_spare", "depth_poor", "sound_speed_poor", "elongated" or
    # "one_sided"
    code: str
    message: str


def geometry_warnings(fix: Fix, range_sigma_m: float) -> list[GeometryWarning]:
    """
    Check how well the survey layout pins down the release.

    Args:
        fix: The result of ``locate``.
        range_sigma_m: Typical random error of one slant range, in metres.

    Returns:
        Warnings, in order of how badly they affect the result: an empty list
        for a well-surrounded release.
    """
    warnings = []

    if fix.alternative is not None:
        ssr = float(fix.residuals_m @ fix.residuals_m)
        alt = fix.alternative
        delta = (float(alt.residuals_m @ alt.residuals_m) - ssr) / range_sigma_m**2
        if delta < MIRROR_MIN_DELTA:
            east, north, _ = LocalFrame(fix.lat, fix.lon).to_local(alt.lat, alt.lon)
            warnings.append(
                GeometryWarning(
                    "mirror",
                    f"A mirror-image position {math.hypot(east, north):.0f} m away, "
                    f"at {alt.lat:.6f}, {alt.lon:.6f} on the other side of the "
                    "ship track, fits almost as well: the ranges cannot reliably "
                    "tell which side the release is on. Add a range from well off "
                    "the track.",
                )
            )

    if len(fix.residuals_m) == len(fix.parameters):
        warnings.append(
            GeometryWarning(
                "no_spare",
                "Three ranges are just enough to fit the position and the depth, "
                "so the misfit is always zero and cannot show a wrong range. "
                f"Compare the fitted depth ({fix.depth_m:.0f} m) with the echo "
                "sounder: a large difference means a range is wrong. Add a "
                "fourth range to check the position.",
            )
        )

    if fix.depth_fitted:
        half_width = 1.96 * fix.depth_sigma_m(range_sigma_m)
        if half_width > DEPTH_RELATIVE_LIMIT * fix.depth_m:
            warnings.append(
                GeometryWarning(
                    "depth_poor",
                    f"The ranges determine the depth poorly ({fix.depth_m:.0f} m "
                    f"\N{PLUS-MINUS SIGN} {half_width:.0f} m at 95%). Use the "
                    "known depth instead, or add ranges from near overhead and "
                    "from all round.",
                )
            )

    if fix.sound_speed_fitted:
        half_width = 1.96 * fix.sound_speed_sigma(range_sigma_m)
        if half_width > SOUND_SPEED_LIMIT:
            warnings.append(
                GeometryWarning(
                    "sound_speed_poor",
                    f"The ranges determine the sound-speed factor poorly "
                    f"({fix.sound_speed_factor:.4f} \N{PLUS-MINUS SIGN} "
                    f"{half_width:.4f} at 95%). Add ranges from both near "
                    "overhead and far off, or give the depth instead of "
                    "fitting it.",
                )
            )

    ellipse = fix.error_ellipse(range_sigma_m)
    if ellipse.semi_major_m > ELONGATION_LIMIT * ellipse.semi_minor_m:
        warnings.append(
            GeometryWarning(
                "elongated",
                f"The position is much less certain along bearing "
                f"{ellipse.azimuth_deg:.0f}\N{DEGREE SIGN} than across it "
                f"(95% ellipse {2 * ellipse.semi_major_m:.0f} m by "
                f"{2 * ellipse.semi_minor_m:.0f} m). Add a range from a "
                "different direction.",
            )
        )

    bearings = sorted(fix.station_bearings_deg)
    # Gaps between neighbouring bearings, including the one across north.
    following = bearings[1:] + bearings[:1]
    gaps = [(b - a) % 360 for a, b in zip(bearings, following, strict=True)]
    if max(gaps) > 180:
        warnings.append(
            GeometryWarning(
                "one_sided",
                f"All ranges were taken from one side of the release (no ship "
                f"within a {max(gaps):.0f}\N{DEGREE SIGN} arc). Add a range "
                "from the opposite side.",
            )
        )

    return warnings
