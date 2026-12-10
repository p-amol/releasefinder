package io.github.pamol.releasefinder.core

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import kotlin.math.abs
import kotlin.math.hypot

/**
 * The map's geometry. Python only checks that its map draws (it is a
 * picture); here the numbers behind the picture are checked against known
 * truth.
 */
class MapGeometryTest {

    private fun mapOf(s: ExactSurvey, depthM: Double = 4744.0, anchor: Pair<Double, Double>? = null): SurveyMapData {
        val fix = locate(s.lats, s.lons, s.rangesM, depthM)
        return surveyMapData(s.lats, s.lons, s.rangesM, fix, anchor)
    }

    /**
     * With exact ranges every circle passes through the fix (the centre of
     * the map's coordinates). Not exactly: the map is flat, and a ship 6 km
     * away sits about 3 m below the flat frame (chapter 3), which the
     * circle's radius ignores. That is far below what a map can show.
     */
    @Test
    fun rangeCirclesPassThroughTheFix() {
        val map = mapOf(exactRing(listOf(1.0, 1.3, 1.6, 0.8)))
        for ((ship, radius) in map.ships.zip(map.radiiM)) {
            assertEquals(hypot(ship.east, ship.north), radius!!, 5.0)
        }
    }

    @Test
    fun aRangeShorterThanTheDepthHasNoCircle() {
        val s = exactRing(List(4) { 1.0 })
        val fix = locate(s.lats, s.lons, s.rangesM, 4744.0)
        val map = surveyMapData(s.lats, s.lons, s.rangesM.mapIndexed { i, r -> if (i == 0) 4700.0 else r }, fix)
        assertNull(map.radiiM[0])
    }

    @Test
    fun theViewFramesEveryShipAndTheFix() {
        val map = mapOf(exactRing(listOf(1.0, 1.3, 1.6, 0.8)))
        for (p in map.ships + MapPoint(0.0, 0.0)) {
            assertTrue(abs(p.east - map.centre.east) < map.halfSizeM, "$p")
            assertTrue(abs(p.north - map.centre.north) < map.halfSizeM, "$p")
        }
    }

    @Test
    fun anchorIsPlacedInMetresFromTheFix() {
        val frame = LocalFrame(0.0, 77.36)
        val drop = frame.toGeographic(300.0, -400.0)
        val map = mapOf(exactRing(List(4) { 1.0 }), anchor = drop.lat to drop.lon)
        val anchor = map.anchor!!
        assertEquals(300.0, anchor.east, 0.01)
        assertEquals(-400.0, anchor.north, 0.01)
    }

    @Test
    fun ellipseOutlineHasTheEllipsesAxes() {
        val ellipse = ErrorEllipse(semiMajorM = 30.0, semiMinorM = 10.0, azimuthDeg = 45.0, confidence = 0.95)
        val points = ellipsePoints(ellipse)
        // t = 0: the end of the long axis, towards the azimuth (north-east).
        assertEquals(30 * Math.sqrt(0.5), points[0].east, 1e-9)
        assertEquals(30 * Math.sqrt(0.5), points[0].north, 1e-9)
        assertEquals(30.0, points.maxOf { hypot(it.east, it.north) }, 0.1)
        assertEquals(10.0, points.minOf { hypot(it.east, it.north) }, 0.1)
        assertEquals(points.first().east, points.last().east, 1e-9) // closed
    }

    /** The first and last agree with Matplotlib's MaxNLocator(5); the middle one is rounder. */
    @Test
    fun niceTicksAreRoundSteps() {
        assertEquals(listOf(0.0, 2.0, 4.0, 6.0, 8.0, 10.0), niceTicks(0.0, 10.0))
        assertEquals(listOf(77.35, 77.36, 77.37), niceTicks(77.343, 77.376).map { Math.round(it * 1e6) / 1e6 })
        assertEquals(listOf(-0.04, -0.02, 0.0, 0.02, 0.04), niceTicks(-0.04, 0.04))
    }

    @Test
    fun gridLinesAreAtRoundDegreesInsideTheView() {
        val frame = LocalFrame(0.003617, 77.36278)
        val ticks = degreeTicks(frame, -6000.0, 6000.0, alongEast = true)
        assertTrue(ticks.size in 3..6, "$ticks")
        for (t in ticks) {
            assertTrue(t.positionM in -6000.0..6000.0)
            val lon = frame.toGeographic(t.positionM, 0.0).lon
            assertEquals("${fixed(lon, 4)}°E", t.label) // the label is the degree value there
        }
        assertTrue(degreeTicks(frame, -6000.0, 6000.0, alongEast = false).all { it.label.endsWith("N") || it.label.endsWith("S") })
    }

    /** Across the ±180° meridian the labels go 179.9°E, 180°, 179.9°W. */
    @Test
    fun gridLinesAcrossTheAntimeridian() {
        val frame = LocalFrame(-60.0, 179.99)
        val labels = degreeTicks(frame, -6000.0, 6000.0, alongEast = true).map { it.label }
        assertTrue("180°" in labels, "$labels")
        assertTrue(labels.first().endsWith("E") && labels.last().endsWith("W"), "$labels")
    }
}
