/*
 * Locate a release on the seafloor from ship slant ranges. A line-by-line
 * port of python/src/releasefinder/solver.py: see that file, and chapters 4
 * and 5 of the guide, for the method. This file holds the fit itself
 * (locate), its error ellipse, and the geometry warnings.
 *
 * The model: the transducer at s_i measures the slant range S_i to the
 * release at r, predicted as rho_i(r) = |s_i - r|. The solver finds the r
 * that minimises sum_i (S_i - rho_i(r))^2, starting from a closed-form linear
 * estimate and refining with Levenberg-Marquardt.
 *
 * Vectors are DoubleArray and matrices Array<DoubleArray> (rows), where the
 * Python uses NumPy arrays. No library is needed.
 */
package io.github.pamol.releasefinder.core

import java.util.Locale
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.sin
import kotlin.math.sqrt

const val MIN_STATIONS = 3

// The solver's unknowns, in order. East and north are always solved for;
// depth and the sound-speed factor optionally (see [rangesNeeded]).
val PARAMETERS = listOf("east", "north", "depth", "sound_speed")

/**
 * The fewest ranges [locate] accepts with these options.
 *
 * Normally one more than there are unknowns, so that the misfit can show
 * whether the ranges agree. Fitting depth alone is the exception: three
 * ranges for three unknowns. That leaves nothing to check the fit with (see
 * the "no_spare" warning), but when only three ranges could be taken it is
 * better than relying on a poor depth, which can move the fix much further.
 */
fun rangesNeeded(fitDepth: Boolean = false, fitSoundSpeed: Boolean = false): Int {
    val spare = if (fitSoundSpeed) 1 else 0
    val unknowns = 2 + (if (fitDepth) 1 else 0) + (if (fitSoundSpeed) 1 else 0)
    return max(MIN_STATIONS, unknowns + spare)
}

// Stations whose spread across their main axis is less than this fraction of
// their spread along it are treated as lying in a line.
const val LINE_RATIO = 0.05

// Two refinements that end closer than this have found the same minimum.
const val SAME_MINIMUM_M = 1.0

/**
 * The solver's result.
 *
 * Not a data class: it holds arrays, and Kotlin compares arrays by identity,
 * so the generated equals() would not compare their contents.
 */
class Fix(
    val lat: Double,
    val lon: Double,
    val depthM: Double,
    /** Measured minus predicted slant range, per station. */
    val residualsM: DoubleArray,
    val iterations: Int,
    val converged: Boolean,
    /**
     * Covariance of the fitted unknowns, in the order of [parameters], per
     * m² of range variance: multiply by sigma² for ranges with random errors
     * of sigma metres. Units are m², except for the sound-speed factor,
     * which has no units.
     */
    val covariance: Array<DoubleArray>,
    /** Direction from the release to each station, clockwise from north. */
    val stationBearingsDeg: List<Double>,
    /** The best fit on the other side of the line through the stations, if distinct. */
    val alternative: Fix? = null,
    /** Which unknowns were fitted, in the order of [PARAMETERS]. */
    val parameters: List<String> = listOf("east", "north"),
    /**
     * Measured range / true distance (1 if not fitted). The deck unit's
     * assumed sound speed divided by this is the true mean sound speed.
     */
    val soundSpeedFactor: Double = 1.0,
) {
    /** Root-mean-square misfit between measured and predicted ranges. */
    val rmsM: Double
        get() = sqrt(residualsM.sumOf { it * it } / residualsM.size)

    /** Whether depth was solved for (`locate(..., fitDepth = true)`). */
    val depthFitted: Boolean
        get() = "depth" in parameters

    /** Whether the sound-speed factor was solved for. */
    val soundSpeedFitted: Boolean
        get() = "sound_speed" in parameters

    private fun sigma(name: String, rangeSigmaM: Double): Double {
        require(name in parameters) { "${name.replace('_', ' ')} was given, not fitted" }
        val i = parameters.indexOf(name)
        return rangeSigmaM * sqrt(covariance[i][i])
    }

    /**
     * Standard deviation of the fitted depth for ranges with random errors
     * of [rangeSigmaM] (multiply by 1.96 for a 95% interval).
     */
    fun depthSigmaM(rangeSigmaM: Double): Double = sigma("depth", rangeSigmaM)

    /**
     * Standard deviation of the fitted sound-speed factor for ranges with
     * random errors of [rangeSigmaM] (a fraction: 0.001 is 0.1%).
     */
    fun soundSpeedSigma(rangeSigmaM: Double): Double = sigma("sound_speed", rangeSigmaM)

    /**
     * Error ellipse of the position for ranges with random errors of
     * [rangeSigmaM] (one standard deviation).
     *
     * The position error is approximately Gaussian with covariance
     * C = sigma² * covariance. Points d with dᵀ C⁻¹ d <= k² form an ellipse
     * whose semi-axes are k * sqrt(eigenvalues of C). For two dimensions
     * dᵀ C⁻¹ d follows a chi-squared distribution with two degrees of
     * freedom, P(<= k²) = 1 - exp(-k² / 2), so k = sqrt(-2 ln(1 - confidence)):
     * 2.45 for 95%.
     *
     * Only random range errors are covered: a wrong depth or sound speed
     * shifts the position by an amount the ellipse does not include. (A
     * fitted depth's uncertainty is included: the east/north block of the
     * covariance is their uncertainty whatever the depth turns out to be.)
     */
    fun errorEllipse(rangeSigmaM: Double, confidence: Double = 0.95): ErrorEllipse {
        require(confidence > 0 && confidence < 1) { "confidence must be between 0 and 1" }
        val k = sqrt(-2 * ln(1 - confidence))
        val horizontal = listOf(covariance[0][0], covariance[0][1], covariance[1][1])
        if (!horizontal.all { it.isFinite() }) {
            return ErrorEllipse(Double.POSITIVE_INFINITY, Double.POSITIVE_INFINITY, Double.NaN, confidence)
        }
        val (a, b, c) = horizontal.map { it * rangeSigmaM * rangeSigmaM }
        val (major, minor, fromEast) = symmetric2x2Eigen(a, b, c)
        return ErrorEllipse(
            semiMajorM = k * sqrt(major),
            semiMinorM = k * sqrt(minor),
            // fromEast is anticlockwise from east; azimuth is clockwise
            // from north.
            azimuthDeg = (90 - Math.toDegrees(fromEast)).mod(180.0),
            confidence = confidence,
        )
    }
}

/**
 * Region that contains the true release position with a given probability.
 *
 * [azimuthDeg] is the direction of the long axis, clockwise from north,
 * between 0 and 180 (an axis has no front or back).
 */
data class ErrorEllipse(
    val semiMajorM: Double,
    val semiMinorM: Double,
    val azimuthDeg: Double,
    val confidence: Double,
)

/**
 * ENU position of a release [depthM] below the sea surface at (east, north).
 *
 * The ENU frame is a flat plane touching the Earth at its origin, so the sea
 * surface drops below it with distance d from the origin, by about
 * d² / (2 R): about 0.3 m at 2 km and 2 m at 5 km.
 */
internal fun releasePosition(east: Double, north: Double, depthM: Double): DoubleArray {
    val drop = (east * east + north * north) / (2 * WGS84_A)
    return doubleArrayOf(east, north, -drop - depthM)
}

/**
 * Predicted slant ranges, scale * |ship - release|, and their derivatives
 * with respect to (east, north, depth, scale): an (n, 4) Jacobian.
 */
internal fun predictedRanges(
    ships: Array<DoubleArray>,
    east: Double,
    north: Double,
    depthM: Double,
    scale: Double,
): Pair<DoubleArray, Array<DoubleArray>> {
    val release = releasePosition(east, north, depthM)
    // Chain rule: d(rho)/d(east) = diff . d(release)/d(east) / rho, where
    // d(release)/d(east) = (1, 0, -east/R) because of the surface drop (and
    // likewise for north). The drop term is tiny, but it must be included: if
    // the slopes are even slightly wrong, the iteration's idea of "the
    // minimum" disagrees with the true one and it keeps proposing sub-mm
    // steps that never improve the fit.
    val upSlope = doubleArrayOf(-east / WGS84_A, -north / WGS84_A)
    val rho = DoubleArray(ships.size)
    val jacobian = Array(ships.size) { DoubleArray(PARAMETERS.size) }
    for (i in ships.indices) {
        val diff = DoubleArray(3) { k -> release[k] - ships[i][k] }
        val r = sqrt(diff[0] * diff[0] + diff[1] * diff[1] + diff[2] * diff[2])
        // A measured range is the true distance times the sound-speed factor.
        rho[i] = scale * r
        jacobian[i][0] = scale * ((diff[0] + diff[2] * upSlope[0]) / r)
        jacobian[i][1] = scale * ((diff[1] + diff[2] * upSlope[1]) / r)
        // Deeper moves the release down: d(release)/d(depth) = (0, 0, -1).
        jacobian[i][2] = scale * (-diff[2] / r)
        jacobian[i][3] = r
    }
    return Pair(rho, jacobian)
}

/**
 * Eigen-decomposition of the symmetric matrix [[a, b], [b, c]].
 *
 * Returns (larger eigenvalue, smaller eigenvalue, angle of the larger one's
 * eigenvector, in radians anticlockwise from the first axis), in closed form.
 */
internal fun symmetric2x2Eigen(a: Double, b: Double, c: Double): Triple<Double, Double, Double> {
    val mean = (a + c) / 2
    val spread = hypot((a - c) / 2, b)
    return Triple(mean + spread, max(mean - spread, 0.0), atan2(2 * b, a - c) / 2)
}

/**
 * Centre and principal axes of the stations' horizontal positions: [along]
 * is the unit vector in the direction the stations are most spread out,
 * [across] is perpendicular to it, and the sd values are the RMS spreads.
 */
internal class StationAxes(
    val centre: DoubleArray,
    val along: DoubleArray,
    val across: DoubleArray,
    val alongSd: Double,
    val acrossSd: Double,
)

internal fun stationAxes(horiz: Array<DoubleArray>): StationAxes {
    val centre = doubleArrayOf(horiz.map { it[0] }.average(), horiz.map { it[1] }.average())
    val d = horiz.map { doubleArrayOf(it[0] - centre[0], it[1] - centre[1]) }
    val (big, small, angle) = symmetric2x2Eigen(
        d.map { it[0] * it[0] }.average(),
        d.map { it[0] * it[1] }.average(),
        d.map { it[1] * it[1] }.average(),
    )
    val along = doubleArrayOf(cos(angle), sin(angle))
    val across = doubleArrayOf(-along[1], along[0])
    return StationAxes(centre, along, across, sqrt(big), sqrt(small))
}

/**
 * Two closed-form starting points for the refinement: one on each side of
 * the line through the stations.
 *
 * For each station, |s_i - r|² = S_i². Subtracting the average of these
 * equations cancels every term quadratic in r, including the unknown depth,
 * leaving equations linear in r's east and north:
 *
 *     2 (s_i - mean(s)) . r = (|s_i|² - mean |s|²) - (S_i² - mean S²)
 *
 * (ignoring the small differences in ship height), solved by linear least
 * squares.
 *
 * If the stations lie in a line those equations only fix the position along
 * the line. Then, with t_i the stations' positions along the line and the
 * release at alpha along and beta across,
 *
 *     alpha from the same differencing as above, in one dimension, and
 *     beta² = mean(S_i² - depth² - (t_i - alpha)²).
 *
 * The second start is the first reflected across the line: near-linear
 * station layouts have a second, mirror-image minimum there.
 */
internal fun firstEstimates(
    ships: Array<DoubleArray>,
    ranges: DoubleArray,
    depthM: Double,
): Pair<DoubleArray, DoubleArray> {
    val n = ships.size
    val horiz = Array(n) { i -> doubleArrayOf(ships[i][0], ships[i][1]) }
    val axes = stationAxes(horiz)
    val centre = axes.centre
    val along = axes.along
    val across = axes.across
    val meanSqRange = ranges.map { it * it }.average()
    val sqRanges = DoubleArray(n) { i -> ranges[i] * ranges[i] - meanSqRange }
    val p: DoubleArray
    if (axes.acrossSd < LINE_RATIO * axes.alongSd) {
        val t = DoubleArray(n) { i -> dot2(horiz[i][0] - centre[0], horiz[i][1] - centre[1], along) }
        val meanTSq = t.map { it * it }.average()
        val alpha = (0 until n).sumOf { i -> t[i] * (t[i] * t[i] - meanTSq - sqRanges[i]) } /
            (2 * t.sumOf { it * it })
        val betaSq = (0 until n).map { i ->
            ranges[i] * ranges[i] - depthM * depthM - (t[i] - alpha) * (t[i] - alpha)
        }.average()
        val beta = sqrt(max(betaSq, 0.0))
        p = DoubleArray(2) { k -> centre[k] + alpha * along[k] + beta * across[k] }
    } else {
        // Least squares for a p = rhs, a = 2 (horiz - centre). NumPy's lstsq
        // is not available, so solve the normal equations (a^T a) p = a^T rhs:
        // only 2 unknowns, and the stations are not in a line here, so a^T a
        // is well conditioned. All stations at one point make it singular;
        // lstsq then gives the smallest p, which is the frame's origin, the
        // centre of the stations, so start from the centre.
        val a = Array(n) { i -> doubleArrayOf(2 * (horiz[i][0] - centre[0]), 2 * (horiz[i][1] - centre[1])) }
        val sq = DoubleArray(n) { i -> horiz[i][0] * horiz[i][0] + horiz[i][1] * horiz[i][1] }
        val meanSq = sq.average()
        val rhs = DoubleArray(n) { i -> (sq[i] - meanSq) - sqRanges[i] }
        p = solveSpd(gram(a), transposeTimes(a, rhs)) ?: centre.copyOf()
    }
    val offset = dot2(p[0] - centre[0], p[1] - centre[1], across)
    return Pair(p, DoubleArray(2) { k -> p[k] - 2 * offset * across[k] })
}

/** The end of one refinement. [p] is (east, north, depth, sound-speed factor). */
internal class Solution(
    val p: DoubleArray,
    val residuals: DoubleArray,
    val jacobian: Array<DoubleArray>,
    val cost: Double, // sum of squared residuals
    val iterations: Int,
    val converged: Boolean,
)

/**
 * Levenberg-Marquardt refinement from the start [start] = (east, north,
 * depth, sound-speed factor). Only the unknowns at indices [free] are
 * adjusted.
 */
internal fun refine(
    ships: Array<DoubleArray>,
    ranges: DoubleArray,
    start: DoubleArray,
    free: List<Int>,
    maxIterations: Int,
    toleranceM: Double,
): Solution {
    // To judge when a step is negligible, express it in metres of range: a
    // change dk in the sound-speed factor changes a range S by about S dk.
    val units = doubleArrayOf(1.0, 1.0, 1.0, ranges.average())
    val metresPerUnit = DoubleArray(free.size) { j -> units[free[j]] }

    // A step in the free unknowns, as a step in all four.
    fun full(step: DoubleArray): DoubleArray {
        val out = DoubleArray(PARAMETERS.size)
        free.forEachIndexed { j, i -> out[i] = step[j] }
        return out
    }

    class Misfit(val residuals: DoubleArray, val jacobian: Array<DoubleArray>, val cost: Double)

    fun misfit(p: DoubleArray): Misfit {
        val (rho, fullJacobian) = predictedRanges(ships, p[0], p[1], p[2], p[3])
        val jacobian = Array(fullJacobian.size) { i -> DoubleArray(free.size) { j -> fullJacobian[i][free[j]] } }
        val residuals = DoubleArray(ranges.size) { i -> ranges[i] - rho[i] }
        return Misfit(residuals, jacobian, residuals.sumOf { it * it })
    }

    var p = start
    var current = misfit(p)
    var damping = 1e-3
    var converged = false
    var iterations = 0
    while (iterations < maxIterations) {
        iterations += 1
        // Gauss-Newton: linearise rho around p and solve for the step that
        // best removes the residuals:  (J^T J) step = J^T residuals.
        // Levenberg-Marquardt adds damping to the diagonal: small damping is
        // a full Gauss-Newton step, large damping a short, cautious one.
        val jtj = gram(current.jacobian)
        val damped = Array(jtj.size) { i -> jtj[i].copyOf().also { it[i] += damping * jtj[i][i] } }
        val step = solveSpd(damped, transposeTimes(current.jacobian, current.residuals))
            ?: break // a direction with no information: cannot step
        val stepM = sqrt(step.indices.sumOf { j -> (step[j] * metresPerUnit[j]).let { it * it } })
        if (stepM < toleranceM) {
            // The best step is negligible: we are at the minimum. (Checking
            // before trying the step matters: at the minimum, rounding makes
            // tiny steps look "not better", and rejecting them would only
            // inflate the damping for no gain.)
            converged = true
            break
        }
        val candidate = DoubleArray(p.size) { i -> p[i] + full(step)[i] }
        val trial = misfit(candidate)
        if (trial.cost < current.cost) { // better: accept, and trust the linearisation more
            p = candidate
            current = trial
            damping = max(damping / 10, 1e-12)
        } else { // worse: reject, and take a shorter step next time
            damping *= 10
        }
    }
    return Solution(p, current.residuals, current.jacobian, current.cost, iterations, converged)
}

/**
 * Find the release position that best fits the measured slant ranges.
 *
 * The fit is refined from a starting point on each side of the line through
 * the stations, and the better result is returned. If the other side has a
 * distinct minimum of its own, it is returned as [Fix.alternative]: with the
 * stations nearly in a line it can fit almost as well.
 *
 * @param lats ship (transducer) latitudes in decimal degrees.
 * @param lons ship longitudes in decimal degrees.
 * @param slantRangesM measured slant range from each position, in metres.
 * @param depthM depth of the release below the transducer, in metres. With
 *     [fitDepth], only a starting guess: the water depth will do.
 * @param fitDepth solve for the depth as well. Three ranges are enough, but
 *     only a fourth can show that one of them is wrong.
 * @param fitSoundSpeed solve for a factor k with measured range = k * true
 *     distance (needs at least 4 ranges, 5 with [fitDepth]).
 * @param maxIterations give up after this many refinement steps.
 * @param toleranceM stop when a step moves the estimate less than this.
 * @throws IllegalArgumentException for lists of different lengths, or too
 *     few ranges for the unknowns.
 */
fun locate(
    lats: List<Double>,
    lons: List<Double>,
    slantRangesM: List<Double>,
    depthM: Double,
    fitDepth: Boolean = false,
    fitSoundSpeed: Boolean = false,
    maxIterations: Int = 100,
    toleranceM: Double = 1e-4,
): Fix {
    val ranges = slantRangesM.toDoubleArray()
    require(lats.size == lons.size && lons.size == ranges.size) {
        "lats, lons and slantRangesM must have the same length"
    }
    val free = listOf(0, 1) + (if (fitDepth) listOf(2) else listOf()) +
        (if (fitSoundSpeed) listOf(3) else listOf())
    val needed = rangesNeeded(fitDepth, fitSoundSpeed)
    require(ranges.size >= needed) {
        val fitted = free.drop(2).map { PARAMETERS[it].replace("_", " ") }
        val what = if (fitted.isEmpty()) "" else " to fit ${fitted.joinToString(" and ")}"
        "need at least $needed ranges$what, got ${ranges.size}"
    }

    val frame = LocalFrame.centredOn(lats, lons)
    val ships = Array(lats.size) { i ->
        val (east, north, up) = frame.toLocal(lats[i], lons[i])
        doubleArrayOf(east, north, up)
    }

    fun solve(start: DoubleArray): Solution {
        val p = doubleArrayOf(start[0], start[1], depthM, 1.0)
        val s = refine(ships, ranges, p, free, maxIterations, toleranceM)
        if (!fitDepth || s.p[2] >= 0) return s
        // A release as far above the ships as it is really below them has
        // almost the same ranges, and a very shallow guess can end there.
        // Turn it over and refine again.
        val below = doubleArrayOf(s.p[0], s.p[1], -s.p[2], s.p[3])
        return refine(ships, ranges, below, free, maxIterations, toleranceM)
    }

    val (best, other) = firstEstimates(ships, ranges, depthM).toList()
        .map { solve(it) }
        .sortedBy { it.cost }

    fun toFix(s: Solution, alternative: Fix? = null): Fix {
        val release = releasePosition(s.p[0], s.p[1], s.p[2])
        val (lat, lon, height) = frame.toGeographic(release[0], release[1], release[2])
        return Fix(
            lat = lat,
            lon = lon,
            depthM = -height,
            residualsM = s.residuals,
            iterations = s.iterations,
            converged = s.converged,
            covariance = inverseSpd(gram(s.jacobian)),
            // Python's % 360 is Kotlin's mod(360.0) (chapter 13).
            stationBearingsDeg = ships.map { ship ->
                Math.toDegrees(atan2(ship[0] - s.p[0], ship[1] - s.p[1])).mod(360.0)
            },
            alternative = alternative,
            parameters = free.map { PARAMETERS[it] },
            soundSpeedFactor = s.p[3],
        )
    }

    val distinct = hypot(best.p[0] - other.p[0], best.p[1] - other.p[1]) > SAME_MINIMUM_M
    return toFix(best, if (distinct) toFix(other) else null)
}

/**
 * Cholesky factor of a symmetric positive-definite matrix: the lower
 * triangular L with L L^T = m, or null if m is (numerically) singular.
 *
 * Column by column, m[j][j] = sum_k L[j][k]² gives the diagonal and
 * m[i][j] = sum_k L[i][k] L[j][k] the entries below it. A pivot that is not
 * clearly positive means a direction the data say nothing about.
 */
internal fun cholesky(m: Array<DoubleArray>): Array<DoubleArray>? {
    val n = m.size
    val factor = Array(n) { DoubleArray(n) }
    for (j in 0 until n) {
        val pivot = m[j][j] - dot(factor[j], factor[j], j)
        if (!(pivot > 1e-12 * m[j][j])) return null // also catches zero and NaN
        factor[j][j] = sqrt(pivot)
        for (i in j + 1 until n) {
            factor[i][j] = (m[i][j] - dot(factor[i], factor[j], j)) / factor[j][j]
        }
    }
    return factor
}

/**
 * Solve m x = b for symmetric positive-definite m, or null if m is singular.
 *
 * With m = L L^T, solve L y = b from the top down, then L^T x = y from the
 * bottom up: each row has only one new unknown.
 */
internal fun solveSpd(m: Array<DoubleArray>, b: DoubleArray): DoubleArray? {
    val factor = cholesky(m) ?: return null
    val n = b.size
    val y = DoubleArray(n)
    for (i in 0 until n) {
        y[i] = (b[i] - dot(factor[i], y, i)) / factor[i][i]
    }
    val x = DoubleArray(n)
    for (i in n - 1 downTo 0) {
        var sum = 0.0
        for (k in i + 1 until n) sum += factor[k][i] * x[k]
        x[i] = (y[i] - sum) / factor[i][i]
    }
    return x
}

/**
 * Inverse of a symmetric positive-definite matrix, column by column.
 *
 * Linearising around the solution, the unknowns' covariance is
 * sigma² (J^T J)^-1 (see solver.py). A singular J^T J leaves a direction
 * unconstrained: infinite variance.
 */
internal fun inverseSpd(m: Array<DoubleArray>): Array<DoubleArray> {
    val n = m.size
    val columns = (0 until n).map { k -> solveSpd(m, DoubleArray(n) { i -> if (i == k) 1.0 else 0.0 }) }
    if (columns.any { it == null }) {
        return Array(n) { DoubleArray(n) { Double.POSITIVE_INFINITY } }
    }
    return Array(n) { i -> DoubleArray(n) { k -> columns[k]!![i] } }
}

// --- Geometry warnings ---------------------------------------------------------

// Warn when the error ellipse is this many times longer than it is wide.
const val ELONGATION_LIMIT = 3.0

// Warn about the mirror-image solution when it fits worse by less than this,
// measured as delta = (SSR_other - SSR_best) / sigma² (SSR: sum of squared
// residuals). Noise e changes the difference mainly through 2 b.e, where b is
// the other side's noise-free misfit; its variance is 4 sigma² |b|², so the
// chance that noise alone makes the wrong side fit better is about
// Phi(-sqrt(delta) / 2). That is 1% at delta = 21.6.
const val MIRROR_MIN_DELTA = 21.6

// Warn about a fitted depth whose 95% interval is wider than this fraction of
// it. An echo-sounder depth is good to about 1-2% (it also assumes a sound
// speed), so a fitted depth less certain than that adds nothing.
const val DEPTH_RELATIVE_LIMIT = 0.02

// Warn about a fitted sound-speed factor whose 95% interval is wider than
// +-1%: the nominal 1500 m/s is usually within a couple of percent of the
// true mean sound speed, so a factor less certain than that adds little.
const val SOUND_SPEED_LIMIT = 0.01

/** A weakness of the survey layout, with a stable code for programs. */
data class GeometryWarning(
    /** "mirror", "no_spare", "depth_poor", "sound_speed_poor", "elongated" or "one_sided" */
    val code: String,
    val message: String,
)

/**
 * Python's f"{x:.Nf}": [x] with [decimals] decimal places. Locale.ROOT
 * keeps the decimal point a point: the default locale would write 0,5 on a
 * phone set to German or French.
 */
fun fixed(x: Double, decimals: Int): String = String.format(Locale.ROOT, "%.${decimals}f", x)

/**
 * Check how well the survey layout pins down the release.
 *
 * [fix] is the result of [locate]; [rangeSigmaM] the typical random error of
 * one slant range, in metres. Returns warnings, in order of how badly they
 * affect the result: an empty list for a well-surrounded release.
 */
fun geometryWarnings(fix: Fix, rangeSigmaM: Double): List<GeometryWarning> {
    val warnings = mutableListOf<GeometryWarning>()

    val alt = fix.alternative
    if (alt != null) {
        val ssr = dot(fix.residualsM, fix.residualsM)
        val delta = (dot(alt.residualsM, alt.residualsM) - ssr) / (rangeSigmaM * rangeSigmaM)
        if (delta < MIRROR_MIN_DELTA) {
            val offset = LocalFrame(fix.lat, fix.lon).toLocal(alt.lat, alt.lon)
            warnings += GeometryWarning(
                "mirror",
                "A mirror-image position ${fixed(hypot(offset.east, offset.north), 0)} m away, " +
                    "at ${fixed(alt.lat, 6)}, ${fixed(alt.lon, 6)} on the other side of the " +
                    "ship track, fits almost as well: the ranges cannot reliably " +
                    "tell which side the release is on. Add a range from well off " +
                    "the track.",
            )
        }
    }

    if (fix.residualsM.size == fix.parameters.size) {
        warnings += GeometryWarning(
            "no_spare",
            "Three ranges are just enough to fit the position and the depth, " +
                "so the misfit is always zero and cannot show a wrong range. " +
                "Compare the fitted depth (${fixed(fix.depthM, 0)} m) with the echo " +
                "sounder: a large difference means a range is wrong. Add a " +
                "fourth range to check the position.",
        )
    }

    if (fix.depthFitted) {
        val halfWidth = 1.96 * fix.depthSigmaM(rangeSigmaM)
        if (halfWidth > DEPTH_RELATIVE_LIMIT * fix.depthM) {
            warnings += GeometryWarning(
                "depth_poor",
                "The ranges determine the depth poorly (${fixed(fix.depthM, 0)} m " +
                    "± ${fixed(halfWidth, 0)} m at 95%). Use the " +
                    "known depth instead, or add ranges from near overhead and " +
                    "from all round.",
            )
        }
    }

    if (fix.soundSpeedFitted) {
        val halfWidth = 1.96 * fix.soundSpeedSigma(rangeSigmaM)
        if (halfWidth > SOUND_SPEED_LIMIT) {
            warnings += GeometryWarning(
                "sound_speed_poor",
                "The ranges determine the sound-speed factor poorly " +
                    "(${fixed(fix.soundSpeedFactor, 4)} ± " +
                    "${fixed(halfWidth, 4)} at 95%). Add ranges from both near " +
                    "overhead and far off, or give the depth instead of " +
                    "fitting it.",
            )
        }
    }

    val ellipse = fix.errorEllipse(rangeSigmaM)
    if (ellipse.semiMajorM > ELONGATION_LIMIT * ellipse.semiMinorM) {
        warnings += GeometryWarning(
            "elongated",
            "The position is much less certain along bearing " +
                "${fixed(ellipse.azimuthDeg, 0)}° than across it " +
                "(95% ellipse ${fixed(2 * ellipse.semiMajorM, 0)} m by " +
                "${fixed(2 * ellipse.semiMinorM, 0)} m). Add a range from a " +
                "different direction.",
        )
    }

    val bearings = fix.stationBearingsDeg.sorted()
    // Gaps between neighbouring bearings, including the one across north.
    val following = bearings.drop(1) + bearings.take(1)
    val gaps = bearings.zip(following) { a, b -> (b - a).mod(360.0) }
    val widest = gaps.max()
    if (widest > 180) {
        warnings += GeometryWarning(
            "one_sided",
            "All ranges were taken from one side of the release (no ship " +
                "within a ${fixed(widest, 0)}° arc). Add a range " +
                "from the opposite side.",
        )
    }

    return warnings
}

// --- Small vector and matrix helpers (NumPy does these in the Python) ------

/** Sum of a[k] * b[k] for k below [count]: NumPy's `a[:count] @ b[:count]`. */
private fun dot(a: DoubleArray, b: DoubleArray, count: Int = a.size): Double {
    var sum = 0.0
    for (k in 0 until count) sum += a[k] * b[k]
    return sum
}

/** (x, y) . v for a two-element v. */
private fun dot2(x: Double, y: Double, v: DoubleArray): Double = x * v[0] + y * v[1]

/** J^T J for a matrix J given as rows: NumPy's `j.T @ j`. */
private fun gram(j: Array<DoubleArray>): Array<DoubleArray> {
    val cols = j[0].size
    return Array(cols) { a -> DoubleArray(cols) { b -> j.sumOf { row -> row[a] * row[b] } } }
}

/** J^T v: NumPy's `j.T @ v`. */
private fun transposeTimes(j: Array<DoubleArray>, v: DoubleArray): DoubleArray =
    DoubleArray(j[0].size) { a -> j.indices.sumOf { i -> j[i][a] * v[i] } }
