package io.github.pamol.releasefinder.core

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** Ports of the advice tests in python/tests/test_app.py, and of the formatting. */
class AdviceTest {

    /**
     * A fix from ships spread evenly round a release at 0°N 77.36°E, at the
     * given horizontal distances (as multiples of the depth), with exact
     * ranges. Python: ring_fix().
     */
    private fun ringFix(radiusRatios: List<Double>, depthM: Double = 4744.0): Triple<Fix, List<Double>, List<Double>> {
        val frame = LocalFrame(0.0, 77.36)
        val release = geodeticToEcef(0.0, 77.36, -depthM)
        val lats = mutableListOf<Double>()
        val lons = mutableListOf<Double>()
        val ranges = mutableListOf<Double>()
        for ((i, ratio) in radiusRatios.withIndex()) {
            val bearing = Math.toRadians(360.0 * i / radiusRatios.size)
            val ship = frame.toGeographic(ratio * depthM * sin(bearing), ratio * depthM * cos(bearing))
            val s = geodeticToEcef(ship.lat, ship.lon)
            lats += ship.lat
            lons += ship.lon
            ranges += sqrt((s.x - release.x).let { it * it } + (s.y - release.y).let { it * it } + (s.z - release.z).let { it * it })
        }
        return Triple(locate(lats, lons, ranges, depthM), lats, lons)
    }

    @Test
    fun aCloseSurveyGetsAdviceWithItsMagnification() {
        val (fix, lats, lons) = ringFix(List(4) { 0.4 })
        val advice = radiusAdvice(fix, lats, lons)!!
        assertTrue("typically 0.4 times the depth" in advice, advice)
        assertTrue("about 2.7 times as far" in advice, advice) // sqrt(1 + 1/0.4²) = 2.69
        assertTrue("about 1.2 times" in advice, advice) // sqrt(1 + 1/1.5²) = 1.20
    }

    @Test
    fun aWideSurveyGetsNoAdvice() {
        val (fix, lats, lons) = ringFix(List(4) { 1.6 })
        assertNull(radiusAdvice(fix, lats, lons))
    }

    @Test
    fun oneRangeFromOverheadDoesNotSetOffTheAdvice() {
        val (fix, lats, lons) = ringFix(listOf(0.05, 1.6, 1.6, 1.6, 1.6))
        assertNull(radiusAdvice(fix, lats, lons))
    }

    /** Python checks this through the running app; here directly. */
    @Test
    fun exampleSurveyIsAdvisedToGoWider() {
        val example = loadExampleData()
        val lats = example.map { it.lat }
        val lons = example.map { it.lon }
        val fix = locate(lats, lons, example.map { it.slantRangeKm * 1000 }, EXAMPLE_DEPTH_M)
        assertTrue("typically 0.4 times the depth" in radiusAdvice(fix, lats, lons)!!)
    }

    @Test
    fun positionsHaveHemispheresAndSixDecimals() {
        assertEquals("0.008671°S", formatLat(-0.008671))
        assertEquals("77.375983°E", formatLon(77.375983))
        assertEquals("0.000000°N", formatLat(0.0))
        assertEquals("179.999990°W", formatLon(-179.99999))
    }
}
