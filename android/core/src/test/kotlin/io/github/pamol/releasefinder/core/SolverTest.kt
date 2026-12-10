package io.github.pamol.releasefinder.core

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows
import org.junit.jupiter.api.fail
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.CsvSource
import org.junit.jupiter.params.provider.ValueSource
import java.util.SplittableRandom
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.ln
import kotlin.math.sqrt

/**
 * Ports of python/tests/test_solver.py, same names in camelCase. The
 * geometry-warning tests follow with that feature.
 *
 * The helpers build surveys around a release we choose (known truth), with
 * ranges computed independently of the solver's local frame.
 */
class SolverTest {

    companion object {
        /** The confidence at which the ellipse's scale factor k is 1. */
        val ONE_SIGMA = 1 - kotlin.math.exp(-0.5)
    }

    /** Ship positions, the slant ranges measured from them, in metres. */
    class Survey(val lats: List<Double>, val lons: List<Double>, val ranges: List<Double>)

    /**
     * Ship positions on a circle around a known release, with exact slant
     * ranges plus Gaussian noise of [noiseM]. Ships are spread evenly round
     * the circle, or placed at [bearingsDeg] (clockwise from north, as seen
     * from the release). Python: survey().
     */
    private fun survey(
        lat: Double,
        lon: Double,
        depthM: Double,
        radiusM: Double,
        n: Int = 6,
        noiseM: Double = 0.0,
        seed: Long = 0,
        bearingsDeg: List<Double>? = null,
    ): Survey {
        // SplittableRandom, not java.util.Random: the latter barely mixes its
        // seed, so its first draws for seeds 0, 1, 2, ... are alike (mean 0.9,
        // not 0), which made the Monte Carlo tests' "noise" far from random.
        // Either way the numbers differ from Python's random.gauss, so noisy
        // tests check statistics, not values.
        val rng = SplittableRandom(seed)
        val (rx, ry, rz) = geodeticToEcef(lat, lon, -depthM)
        val mPerDegLat = 111_000.0
        val mPerDegLon = 111_000.0 * cos(Math.toRadians(lat))
        val bearings = bearingsDeg ?: List(n) { k -> 90 - Math.toDegrees(2 * Math.PI * k / n + 0.3) }
        val lats = mutableListOf<Double>()
        val lons = mutableListOf<Double>()
        val ranges = mutableListOf<Double>()
        for (bearing in bearings) {
            val b = Math.toRadians(bearing)
            val shipLat = lat + radiusM * cos(b) / mPerDegLat
            val shipLon = (lon + radiusM * kotlin.math.sin(b) / mPerDegLon + 180).mod(360.0) - 180
            val (sx, sy, sz) = geodeticToEcef(shipLat, shipLon, 0.0)
            lats += shipLat
            lons += shipLon
            ranges += sqrt((sx - rx) * (sx - rx) + (sy - ry) * (sy - ry) + (sz - rz) * (sz - rz)) +
                noiseM * rng.nextGaussian()
        }
        return Survey(lats, lons, ranges)
    }

    /** Horizontal distance between a fix and a true position, in metres. */
    private fun missM(fix: Fix, lat: Double, lon: Double): Double {
        val dn = (fix.lat - lat) * 111_000.0
        val de = ((fix.lon - lon + 180).mod(360.0) - 180) * 111_000.0 * cos(Math.toRadians(lat))
        return hypot(de, dn)
    }

    @ParameterizedTest(name = "at {0}, {1}")
    @CsvSource("0.0, 77.36", "45.0, -30.0", "72.0, 10.0", "-60.0, 179.99")
    fun recoversExactPosition(lat: Double, lon: Double) {
        val s = survey(lat, lon, depthM = 4000.0, radiusM = 6000.0)
        val fix = locate(s.lats, s.lons, s.ranges, depthM = 4000.0)
        assertTrue(fix.converged)
        assertTrue(missM(fix, lat, lon) < 0.01)
        assertEquals(4000.0, fix.depthM, 0.01)
        assertTrue(fix.rmsM < 0.001)
    }

    @Test
    fun noisyRangesGoodGeometry() {
        val s = survey(10.0, 70.0, depthM = 4700.0, radiusM = 7000.0, n = 8, noiseM = 5.0, seed = 3)
        val fix = locate(s.lats, s.lons, s.ranges, depthM = 4700.0)
        assertTrue(missM(fix, 10.0, 70.0) < 10)
        assertTrue(fix.rmsM in 2.0..10.0, "rms ${fix.rmsM} should reflect the 5 m noise")
    }

    /** A range shorter than the depth (noise, ship overhead) is still usable. */
    @Test
    fun shipDirectlyOverhead() {
        val s = survey(10.0, 70.0, depthM = 4700.0, radiusM = 7000.0, n = 5)
        val fix = locate(s.lats + 10.0, s.lons + 70.0, s.ranges + (4700.0 - 3.0), depthM = 4700.0)
        assertTrue(fix.converged)
        assertTrue(missM(fix, 10.0, 70.0) < 5)
    }

    @Test
    fun tooFewRanges() {
        val e = assertThrows<IllegalArgumentException> {
            locate(listOf(0.0, 0.01), listOf(0.0, 0.01), listOf(5000.0, 5000.0), depthM = 4000.0)
        }
        assertTrue("at least 3" in e.message!!)
    }

    @Test
    fun mismatchedLengths() {
        val e = assertThrows<IllegalArgumentException> {
            locate(listOf(0.0, 0.01, 0.02), listOf(0.0, 0.01), List(3) { 5000.0 }, depthM = 4000.0)
        }
        assertTrue("same length" in e.message!!)
    }

    // --- Error ellipse ----------------------------------------------------------

    /** A Fix with a chosen covariance, to test the ellipse arithmetic alone. */
    private fun fixWithCovariance(vararg rows: DoubleArray) = Fix(
        lat = 0.0,
        lon = 0.0,
        depthM = 0.0,
        residualsM = DoubleArray(3),
        iterations = 1,
        converged = true,
        covariance = arrayOf(*rows),
        stationBearingsDeg = listOf(0.0, 120.0, 240.0),
    )

    @Test
    fun ellipseAxesAlongEastAndNorth() {
        val e = fixWithCovariance(doubleArrayOf(4.0, 0.0), doubleArrayOf(0.0, 1.0)).errorEllipse(1.0, ONE_SIGMA)
        assertEquals(2.0, e.semiMajorM, 1e-9)
        assertEquals(1.0, e.semiMinorM, 1e-9)
        assertEquals(90.0, e.azimuthDeg, 1e-9) // long axis east-west
    }

    @Test
    fun ellipseRotatedToNorthEast() {
        // Variance 4 along (1, 1)/sqrt(2) and 1 along (1, -1)/sqrt(2).
        val e = fixWithCovariance(doubleArrayOf(2.5, 1.5), doubleArrayOf(1.5, 2.5)).errorEllipse(1.0, ONE_SIGMA)
        assertEquals(2.0, e.semiMajorM, 1e-9)
        assertEquals(1.0, e.semiMinorM, 1e-9)
        assertEquals(45.0, e.azimuthDeg, 1e-9)
    }

    @Test
    fun ellipseScalesWithSigmaAndConfidence() {
        val fix = fixWithCovariance(doubleArrayOf(4.0, 0.0), doubleArrayOf(0.0, 1.0))
        assertEquals(6.0, fix.errorEllipse(3.0, ONE_SIGMA).semiMajorM, 1e-9)
        assertEquals(2 * 2.4477, fix.errorEllipse(1.0, 0.95).semiMajorM, 2 * 2.4477 * 1e-4)
        val e = assertThrows<IllegalArgumentException> { fix.errorEllipse(1.0, 1.0) }
        assertTrue("confidence" in e.message!!)
    }

    @Test
    fun ellipseUnconstrainedDirection() {
        val inf = Double.POSITIVE_INFINITY
        val e = fixWithCovariance(doubleArrayOf(inf, inf), doubleArrayOf(inf, inf)).errorEllipse(5.0)
        assertEquals(inf, e.semiMajorM)
    }

    @Test
    fun ellipseRoundWhenShipsSurroundRelease() {
        val s = survey(30.0, 20.0, depthM = 4000.0, radiusM = 6000.0, n = 8)
        val e = locate(s.lats, s.lons, s.ranges, depthM = 4000.0).errorEllipse(5.0)
        assertEquals(e.semiMajorM, e.semiMinorM, 0.01 * e.semiMajorM)
    }

    /** Ships to the east pin down east-west well, north-south poorly. */
    @Test
    fun ellipseLongNorthSouthWhenShipsAllEast() {
        val s = survey(30.0, 20.0, depthM = 4000.0, radiusM = 6000.0, bearingsDeg = listOf(60.0, 90.0, 120.0))
        val e = locate(s.lats, s.lons, s.ranges, depthM = 4000.0).errorEllipse(5.0)
        assertTrue(e.semiMajorM > 2 * e.semiMinorM) // 2.2 here; 1.0 when surrounded
        assertTrue(minOf(e.azimuthDeg, 180 - e.azimuthDeg) < 5) // close to north-south
    }

    /**
     * Monte Carlo check against known truth: with 5 m range noise, the 95%
     * ellipse must contain the true position in about 95% of noisy surveys.
     */
    @ParameterizedTest(name = "{0}")
    @CsvSource("surrounded, ''", "all-east, 60 90 120", "four, 0 100 200 300")
    fun ellipseContainsTruth95PercentOfTheTime(name: String, bearings: String) {
        val bearingsDeg = bearings.takeIf { it.isNotEmpty() }?.split(" ")?.map { it.toDouble() }
        val (lat, lon, sigma, trials) = listOf(-20.0, 100.0, 5.0, 400.0)
        val truth = LocalFrame(lat, lon)
        val k2 = -2 * ln(1 - 0.95)
        var inside = 0
        for (seed in 0L until trials.toLong()) {
            val s = survey(lat, lon, 4000.0, 6000.0, noiseM = sigma, seed = seed, bearingsDeg = bearingsDeg)
            val fix = locate(s.lats, s.lons, s.ranges, depthM = 4000.0)
            val (east, north) = eastNorth(truth, fix)
            val d = doubleArrayOf(east, north)
            // dᵀ (sigma² covariance)⁻¹ d, the squared "distance in sigmas"
            val inverse = inverseSpd(fix.covariance)
            val m2 = (0..1).sumOf { i -> (0..1).sumOf { j -> d[i] * inverse[i][j] * d[j] } } / (sigma * sigma)
            if (m2 <= k2) inside++
        }
        // Binomial standard deviation is sqrt(0.95 * 0.05 / 400) = 1.1%.
        assertTrue(inside / trials in 0.91..0.99, "$inside of ${trials.toInt()} inside")
    }

    // --- Ships in a line and the mirror-image solution -----------------------

    /**
     * Ships on a north-south track [eastM] east of a known release, bowed a
     * further [bendM] east at the ends (a parabola). The frame is centred on
     * the release. Python: track_survey().
     */
    private fun trackSurvey(
        lat: Double,
        lon: Double,
        depthM: Double,
        eastM: Double,
        northsM: List<Double>,
        bendM: Double = 0.0,
        noiseM: Double = 0.0,
        seed: Long = 0,
    ): Pair<Survey, LocalFrame> {
        val frame = LocalFrame(lat, lon)
        val (rx, ry, rz) = geodeticToEcef(lat, lon, -depthM)
        val rng = SplittableRandom(seed)
        val span = northsM.maxOf { abs(it) }
        val lats = mutableListOf<Double>()
        val lons = mutableListOf<Double>()
        val ranges = mutableListOf<Double>()
        for (north in northsM) {
            val ship = frame.toGeographic(eastM + bendM * (north / span) * (north / span), north)
            val (sx, sy, sz) = geodeticToEcef(ship.lat, ship.lon)
            lats += ship.lat
            lons += ship.lon
            ranges += sqrt((sx - rx) * (sx - rx) + (sy - ry) * (sy - ry) + (sz - rz) * (sz - rz)) +
                noiseM * rng.nextGaussian()
        }
        return Pair(Survey(lats, lons, ranges), frame)
    }

    private fun eastNorth(frame: LocalFrame, fix: Fix): Pair<Double, Double> {
        val enu = frame.toLocal(fix.lat, fix.lon)
        return Pair(enu.east, enu.north)
    }

    /**
     * Ships in a line cannot tell which side of it the release is on: the
     * truth and its reflection across the track fit equally well, and both
     * must be found.
     */
    @ParameterizedTest(name = "{0}")
    @CsvSource(
        "three, 30.0, 20.0, -4000 0 4000",
        "five, 30.0, 20.0, -4000 -2000 0 2000 4000",
        "southern-antimeridian, -60.0, 179.99, -4000 0 4000",
    )
    fun straightTrackGivesTruthAndItsMirror(name: String, lat: Double, lon: Double, norths: String) {
        val (s, frame) = trackSurvey(lat, lon, 4000.0, 3000.0, norths.split(" ").map { it.toDouble() })
        val fix = locate(s.lats, s.lons, s.ranges, depthM = 4000.0)
        val alternative = fix.alternative ?: fail("no mirror-image fit")
        val found = listOf(eastNorth(frame, fix), eastNorth(frame, alternative)).sortedBy { it.first }
        assertEquals(0.0, found[0].first, 0.01) // the truth
        assertEquals(0.0, found[0].second, 0.01)
        assertEquals(6000.0, found[1].first, 0.01) // its mirror image
        assertEquals(0.0, found[1].second, 0.01)
        assertTrue(fix.rmsM < 0.001 && alternative.rmsM < 0.001)
    }

    @Test
    fun releaseDirectlyUnderTheTrack() {
        val (s, frame) = trackSurvey(30.0, 20.0, 4000.0, 0.0, listOf(-4000.0, 0.0, 4000.0))
        val fix = locate(s.lats, s.lons, s.ranges, depthM = 4000.0)
        val (east, north) = eastNorth(frame, fix)
        assertEquals(0.0, east, 0.01)
        assertEquals(0.0, north, 0.01)
        assertNull(fix.alternative) // no other side to be on
    }

    /** A track bent by even 30 m over 8 km tells the sides apart, given 5 m noise. */
    @ParameterizedTest(name = "bend {0} m")
    @ValueSource(doubles = [30.0, 300.0])
    fun bentTrackPicksTheRightSide(bendM: Double) {
        for (seed in 0L until 10L) {
            val (s, frame) = trackSurvey(
                30.0, 20.0, 4000.0, 3000.0, listOf(-4000.0, 0.0, 4000.0), bendM, noiseM = 5.0, seed = seed,
            )
            val fix = locate(s.lats, s.lons, s.ranges, depthM = 4000.0)
            val (east, north) = eastNorth(frame, fix)
            assertTrue(hypot(east, north) < 50, "seed $seed: ${hypot(east, north)} m from the truth")
            assertTrue(fix.alternative!!.rmsM > fix.rmsM, "seed $seed")
        }
    }

    // --- Hand-written linear algebra -----------------------------------------

    /**
     * Python checks against numpy.linalg; here there is no NumPy, so check
     * the defining properties instead: m x = b, and m times its inverse is
     * the identity.
     */
    @ParameterizedTest(name = "{0} x {0}")
    @ValueSource(ints = [2, 3, 4])
    fun spdSolveAndInverse(n: Int) {
        val rng = SplittableRandom(n.toLong())
        val a = Array(n + 3) { DoubleArray(n) { rng.nextGaussian() } }
        // m = a^T a: symmetric positive definite, like J^T J
        val m = Array(n) { i -> DoubleArray(n) { j -> a.sumOf { row -> row[i] * row[j] } } }
        val b = DoubleArray(n) { rng.nextGaussian() }
        val x = solveSpd(m, b)!!
        for (i in 0 until n) {
            assertEquals(b[i], (0 until n).sumOf { k -> m[i][k] * x[k] }, 1e-9)
        }
        val inverse = inverseSpd(m)
        for (i in 0 until n) {
            for (j in 0 until n) {
                val product = (0 until n).sumOf { k -> m[i][k] * inverse[k][j] }
                assertEquals(if (i == j) 1.0 else 0.0, product, 1e-9)
            }
        }
    }

    @Test
    fun spdSingularMatrix() {
        val m = arrayOf(doubleArrayOf(1.0, 2.0, 0.0), doubleArrayOf(2.0, 4.0, 0.0), doubleArrayOf(0.0, 0.0, 1.0))
        assertNull(solveSpd(m, DoubleArray(3) { 1.0 }))
        assertTrue(inverseSpd(m).all { row -> row.all { it.isInfinite() } })
    }

    // --- Fitting depth --------------------------------------------------------

    @ParameterizedTest(name = "at {0}, {1}")
    @CsvSource("0.0, 77.36", "72.0, 10.0", "-60.0, 179.99")
    fun fitDepthRecoversTruthFromAPoorGuess(lat: Double, lon: Double) {
        val s = survey(lat, lon, depthM = 4000.0, radiusM = 6000.0)
        val fix = locate(s.lats, s.lons, s.ranges, depthM = 4300.0, fitDepth = true)
        assertTrue(fix.converged && fix.depthFitted)
        assertEquals(4000.0, fix.depthM, 0.01)
        assertTrue(missM(fix, lat, lon) < 0.01)
    }

    @Test
    fun fitDepthNeedsFourRanges() {
        val s = survey(30.0, 20.0, depthM = 4000.0, radiusM = 6000.0, n = 3)
        val e = assertThrows<IllegalArgumentException> {
            locate(s.lats, s.lons, s.ranges, depthM = 4000.0, fitDepth = true)
        }
        assertTrue("at least 4 ranges to fit depth" in e.message!!)
    }

    @Test
    fun depthSigmaOnlyWhenFitted() {
        val s = survey(30.0, 20.0, depthM = 4000.0, radiusM = 6000.0)
        val e = assertThrows<IllegalArgumentException> {
            locate(s.lats, s.lons, s.ranges, depthM = 4000.0).depthSigmaM(5.0)
        }
        assertTrue("not fitted" in e.message!!)
    }

    /** With a symmetric layout a depth error shifts every range alike. */
    @Test
    fun surroundingShipsFitDepthAtNoCostToPosition() {
        val s = survey(30.0, 20.0, depthM = 4000.0, radiusM = 6000.0)
        val fitted = locate(s.lats, s.lons, s.ranges, depthM = 4000.0, fitDepth = true)
        val fixed = locate(s.lats, s.lons, s.ranges, depthM = 4000.0)
        val expected = fixed.errorEllipse(5.0).semiMajorM
        assertEquals(expected, fitted.errorEllipse(5.0).semiMajorM, 0.01 * expected)
        assertTrue(fitted.depthSigmaM(5.0) < 5.0)
    }

    /** Monte Carlo against known truth: the 95% depth interval holds ~95%. */
    @ParameterizedTest(name = "{0}")
    @CsvSource("surrounded, ''", "one-sided, 30 75 120 165")
    fun depthSigmaMatchesScatter(name: String, bearings: String) {
        val bearingsDeg = bearings.takeIf { it.isNotEmpty() }?.split(" ")?.map { it.toDouble() }
        val trials = 300
        val sigma = 5.0
        var inside = 0
        for (seed in 0L until trials.toLong()) {
            val s = survey(30.0, 20.0, 4000.0, 6000.0, noiseM = sigma, seed = seed, bearingsDeg = bearingsDeg)
            val fix = locate(s.lats, s.lons, s.ranges, depthM = 4050.0, fitDepth = true)
            if (abs(fix.depthM - 4000) <= 1.96 * fix.depthSigmaM(sigma)) inside++
        }
        assertTrue(inside.toDouble() / trials in 0.91..0.99, "$inside of $trials inside")
    }

    // --- Fitting a sound-speed factor -----------------------------------------

    /**
     * Ships on concentric circles (radius 0: one ship overhead), with every
     * range multiplied by [factor], as a deck unit with the wrong sound speed
     * would report them. Python: rings().
     */
    private fun rings(radii: List<Double>, factor: Double = 1.0, noiseM: Double = 0.0, seed: Long = 0): Survey {
        val lats = mutableListOf<Double>()
        val lons = mutableListOf<Double>()
        val ranges = mutableListOf<Double>()
        for ((j, radius) in radii.withIndex()) {
            // Each ring its own seed, so that rings do not share noise.
            val ringSeed = seed * 10 + j
            val s = if (radius > 0) {
                survey(30.0, 20.0, 4000.0, radius, n = 6, noiseM = noiseM, seed = ringSeed)
            } else {
                survey(30.0, 20.0, 4000.0, radius, noiseM = noiseM, seed = ringSeed, bearingsDeg = listOf(0.0))
            }
            lats += s.lats
            lons += s.lons
            ranges += s.ranges.map { factor * it }
        }
        return Survey(lats, lons, ranges)
    }

    @ParameterizedTest(name = "{0}")
    @CsvSource(
        "circle, 6000, false",
        "circle+overhead+depth, 6000 0, true",
        "two-rings+depth, 2000 8000, true",
    )
    fun fitSoundSpeedRecoversTruth(name: String, radii: String, fitDepth: Boolean) {
        val s = rings(radii.split(" ").map { it.toDouble() }, factor = 1.02)
        // A fitted depth starts from a poor guess; a given one must be right.
        val depthM = if (fitDepth) 4200.0 else 4000.0
        val fix = locate(s.lats, s.lons, s.ranges, depthM, fitDepth = fitDepth, fitSoundSpeed = true)
        assertTrue(fix.converged && fix.soundSpeedFitted)
        assertEquals(1.02, fix.soundSpeedFactor, 1e-6)
        assertEquals(4000.0, fix.depthM, 0.01)
        assertTrue(missM(fix, 30.0, 20.0) < 0.01)
    }

    /** Why the factor matters: a 2% error moves a one-sided fix by ~100 m. */
    @Test
    fun ignoringSoundSpeedMovesAOneSidedFix() {
        val s = survey(30.0, 20.0, 4000.0, 6000.0, bearingsDeg = listOf(30.0, 60.0, 90.0, 120.0, 150.0))
        val ranges = s.ranges.map { 1.02 * it }
        assertTrue(missM(locate(s.lats, s.lons, ranges, depthM = 4000.0), 30.0, 20.0) > 50)
        val fix = locate(s.lats, s.lons, ranges, depthM = 4000.0, fitSoundSpeed = true)
        assertTrue(missM(fix, 30.0, 20.0) < 0.01)
    }

    @Test
    fun fitSoundSpeedNeedsEnoughRanges() {
        val s = rings(listOf(6000.0))
        val e = assertThrows<IllegalArgumentException> {
            locate(s.lats.take(4), s.lons.take(4), s.ranges.take(4), 4000.0, fitDepth = true, fitSoundSpeed = true)
        }
        assertTrue("at least 5 ranges to fit depth and sound" in e.message!!)
        val notFitted = assertThrows<IllegalArgumentException> {
            locate(s.lats, s.lons, s.ranges, 4000.0).soundSpeedSigma(5.0)
        }
        assertTrue("sound speed was given, not fitted" in notFitted.message!!)
    }

    /** Monte Carlo against known truth: the 95% interval holds ~95%. */
    @ParameterizedTest(name = "{0}")
    @CsvSource("depth-given, 6000 0, false", "depth-fitted, 2000 8000, true")
    fun soundSpeedSigmaMatchesScatter(name: String, radii: String, fitDepth: Boolean) {
        val trials = 300
        val sigma = 5.0
        var inside = 0
        for (seed in 0L until trials.toLong()) {
            val s = rings(radii.split(" ").map { it.toDouble() }, factor = 1.02, noiseM = sigma, seed = seed)
            val fix = locate(s.lats, s.lons, s.ranges, 4000.0, fitDepth = fitDepth, fitSoundSpeed = true)
            if (abs(fix.soundSpeedFactor - 1.02) <= 1.96 * fix.soundSpeedSigma(sigma)) inside++
        }
        assertTrue(inside.toDouble() / trials in 0.91..0.99, "$inside of $trials inside")
    }
}
