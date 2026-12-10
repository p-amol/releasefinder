package io.github.pamol.releasefinder.core

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource
import kotlin.math.abs
import kotlin.math.sqrt
import kotlin.random.Random

/** Ports of python/tests/test_geodesy.py, one test per Python test, same names. */
class GeodesyTest {

    @Test
    fun equatorialRadius() {
        val (x, y, z) = geodeticToEcef(0.0, 0.0)
        assertEquals(6378137.0, x, 1e-6)
        assertEquals(0.0, y, 1e-6)
        assertEquals(0.0, z, 1e-6)
    }

    @Test
    fun ecefRoundTrip() {
        for (lat in listOf(-89.9, -60.0, 0.0, 30.0, 70.0, 89.99)) {
            for (lon in listOf(-179.99, 0.0, 77.36, 179.99)) {
                val (x, y, z) = geodeticToEcef(lat, lon, -4744.0)
                val back = ecefToGeodetic(x, y, z)
                val where = "at lat $lat, lon $lon"
                assertEquals(lat, back.lat, 1e-6, where)
                assertEquals(lon, back.lon, 1e-6, where)
                assertEquals(-4744.0, back.h, 1e-6, where)
            }
        }
    }

    @Test
    fun shortLatitudeStepAtEquator() {
        // WGS84: one degree of latitude at the equator is 110574.3 m long
        val frame = LocalFrame(0.0, 77.0)
        val north = frame.toLocal(0.01, 77.0).north
        assertEquals(1105.743, north, 0.01)
    }

    @Test
    fun axesPointEastNorthUp() {
        val frame = LocalFrame(45.0, 10.0)
        val toEast = frame.toLocal(45.0, 10.001)
        assertTrue(toEast.east > 0 && abs(toEast.north) < 0.01)
        val toNorth = frame.toLocal(45.001, 10.0)
        assertTrue(toNorth.north > 0 && abs(toNorth.east) < 0.01)
        assertEquals(-100.0, frame.toLocal(45.0, 10.0, h = -100.0).up, 1e-6)
    }

    @ParameterizedTest
    @ValueSource(doubles = [0.0, 45.0, 70.0, 89.9])
    fun localRoundTrip(lat0: Double) {
        val frame = LocalFrame(lat0, 179.99)
        val rng = Random(1)
        repeat(50) {
            val lat = (lat0 + rng.nextDouble(-0.04, 0.04)).coerceIn(-89.999, 89.999)
            val lon = (179.99 + rng.nextDouble(-0.04, 0.04) + 180).mod(360.0) - 180
            val (east, north, up) = frame.toLocal(lat, lon, -3000.0)
            val back = frame.toGeographic(east, north, up)
            assertEquals(lat, back.lat, 1e-6)
            assertEquals(lon, back.lon, 1e-6)
            assertEquals(-3000.0, back.h, 1e-6)
        }
    }

    /**
     * Within a survey area, straight-line distances agree with the exact
     * geodesic. Kotlin has no pyproj, so the geodesic distances were computed
     * once with pyproj (WGS84), from the same kind of random points as the
     * Python test: two points up to 5 km from (lat0, 179.99), so many pairs
     * straddle the ±180° meridian.
     */
    @Test
    fun distancesMatchGeodesic() {
        // lat1, lon1, lat2, lon2 (degrees), geodesic distance (m)
        val cases = listOf(
            doubleArrayOf(0.019161487, 179.961773458, -0.010279831, 179.995565892, 4974.8148),
            doubleArrayOf(-0.018264578, 179.988712624, 0.002890785, 179.976682521, 2695.4507),
            doubleArrayOf(-0.026094963, 179.993839175, 0.019122209, 179.977627585, 5315.5789),
            doubleArrayOf(44.993233178, -179.963032684, 44.991704876, 179.979246330, 4554.8808),
            doubleArrayOf(45.037290897, 179.956500378, 45.014981246, 179.936822393, 2924.4058),
            doubleArrayOf(44.987875730, -179.966993327, 45.024760676, 179.964238725, 6796.7385),
            doubleArrayOf(69.995555704, 179.992295624, 69.974926963, -179.977890270, 2567.9489),
            doubleArrayOf(70.036997879, 179.924100632, 69.961621520, -179.993720345, 8975.6394),
            doubleArrayOf(69.997592107, -179.904833783, 69.999399908, 179.989446177, 4042.4073),
            doubleArrayOf(79.996605830, 179.889066973, 80.013521767, 179.836231137, 2148.6248),
            doubleArrayOf(80.022101247, 179.990915745, 80.007352656, 179.943481974, 1885.6843),
            doubleArrayOf(79.982199963, -179.810519080, 80.009168524, -179.873477883, 3249.6246),
        )
        for ((lat1, lon1, lat2, lon2, geodesic) in cases) {
            val frame = LocalFrame((lat1 + lat2) / 2, 179.99)
            val a = frame.toLocal(lat1, lon1)
            val b = frame.toLocal(lat2, lon2)
            val chord = sqrt(sq(a.east - b.east) + sq(a.north - b.north) + sq(a.up - b.up))
            assertEquals(geodesic, chord, 0.002, "from ($lat1, $lon1) to ($lat2, $lon2)") // 2 mm
        }
    }

    @Test
    fun centreStraddlingTheAntimeridian() {
        val frame = LocalFrame.centredOn(listOf(0.0, 0.0), listOf(179.9, -179.9))
        assertEquals(180.0, abs(frame.lon0), 1e-9)
    }

    private fun sq(v: Double) = v * v
}
