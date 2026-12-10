/*
 * Conversion between geographic coordinates and a local east/north/up frame
 * in metres. A line-by-line port of python/src/releasefinder/geodesy.py; see
 * that file, and chapter 2 of the guide, for the explanation.
 *
 * How: geographic (lat, lon, height) -> ECEF -> ENU.
 *
 * - ECEF ("Earth-centred, Earth-fixed") is an ordinary 3D Cartesian system
 *   with its origin at the Earth's centre, on the WGS84 ellipsoid (the Earth
 *   model GPS positions refer to).
 * - ENU ("east, north, up") is ECEF shifted to the reference point and
 *   rotated so the axes point east, north and up there.
 *
 * Both steps are exact, so distances are correct at any latitude and across
 * the ±180° meridian. Heights are above the WGS84 ellipsoid: a ship is at
 * height 0 and a release at depth d is at -d.
 */
package io.github.pamol.releasefinder.core

import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.sin
import kotlin.math.sqrt

// WGS84 ellipsoid
const val WGS84_A = 6378137.0 // semi-major axis (equatorial radius), metres
const val WGS84_F = 1.0 / 298.257223563 // flattening
const val WGS84_E2 = WGS84_F * (2 - WGS84_F) // first eccentricity squared

/** A point in ECEF coordinates, metres. */
data class Ecef(val x: Double, val y: Double, val z: Double)

/** Latitude and longitude in degrees, height above the ellipsoid in metres. */
data class Geodetic(val lat: Double, val lon: Double, val h: Double)

/** A point in a local frame: metres east, north and up from its origin. */
data class Enu(val east: Double, val north: Double, val up: Double)

/** Latitude/longitude in degrees and height in metres -> ECEF (x, y, z) in metres. */
fun geodeticToEcef(lat: Double, lon: Double, h: Double = 0.0): Ecef {
    val phi = Math.toRadians(lat)
    val lam = Math.toRadians(lon)
    val sinPhi = sin(phi)
    // Prime-vertical radius of curvature: distance from the surface to the
    // polar axis along the local vertical.
    val n = WGS84_A / sqrt(1 - WGS84_E2 * sinPhi * sinPhi)
    val x = (n + h) * cos(phi) * cos(lam)
    val y = (n + h) * cos(phi) * sin(lam)
    val z = (n * (1 - WGS84_E2) + h) * sinPhi
    return Ecef(x, y, z)
}

/** ECEF (x, y, z) in metres -> latitude, longitude in degrees and height in metres. */
fun ecefToGeodetic(x: Double, y: Double, z: Double): Geodetic {
    val lon = atan2(y, x)
    val p = hypot(x, y) // distance from the polar axis
    // Latitude has no closed form on an ellipsoid; iterate from the spherical
    // guess. Each pass gains several digits; 5 passes reach sub-millimetre.
    var phi = atan2(z, p * (1 - WGS84_E2))
    var h = 0.0
    repeat(5) {
        val sinPhi = sin(phi)
        val n = WGS84_A / sqrt(1 - WGS84_E2 * sinPhi * sinPhi)
        h = if (abs(sinPhi) < 0.9) { // pick the form that stays well-conditioned
            p / cos(phi) - n
        } else { // near the poles cos(phi) -> 0
            z / sinPhi - n * (1 - WGS84_E2)
        }
        phi = atan2(z, p * (1 - WGS84_E2 * n / (n + h)))
    }
    return Geodetic(Math.toDegrees(phi), Math.toDegrees(lon), h)
}

/** A local east/north/up frame (metres) with its origin at (lat0, lon0, height 0). */
data class LocalFrame(val lat0: Double, val lon0: Double) {

    /** Rows are the east, north and up unit vectors expressed in ECEF. */
    private fun rotation(): Array<DoubleArray> {
        val phi = Math.toRadians(lat0)
        val lam = Math.toRadians(lon0)
        val sp = sin(phi)
        val cp = cos(phi)
        val sl = sin(lam)
        val cl = cos(lam)
        return arrayOf(
            doubleArrayOf(-sl, cl, 0.0), // east
            doubleArrayOf(-sp * cl, -sp * sl, cp), // north
            doubleArrayOf(cp * cl, cp * sl, sp), // up
        )
    }

    /** Latitude/longitude (degrees) and height (m) -> (east, north, up) in metres. */
    fun toLocal(lat: Double, lon: Double, h: Double = 0.0): Enu {
        val (x0, y0, z0) = geodeticToEcef(lat0, lon0)
        val (x, y, z) = geodeticToEcef(lat, lon, h)
        val d = doubleArrayOf(x - x0, y - y0, z - z0)
        val (e, n, u) = rotation().map { r -> r[0] * d[0] + r[1] * d[1] + r[2] * d[2] }
        return Enu(e, n, u)
    }

    /** (east, north, up) in metres -> latitude, longitude (degrees) and height (m). */
    fun toGeographic(east: Double, north: Double, up: Double = 0.0): Geodetic {
        val (x0, y0, z0) = geodeticToEcef(lat0, lon0)
        val rot = rotation()
        val enu = doubleArrayOf(east, north, up)
        // The rotation is orthonormal, so its inverse is its transpose.
        val (dx, dy, dz) = (0..2).map { i -> rot[0][i] * enu[0] + rot[1][i] * enu[1] + rot[2][i] * enu[2] }
        return ecefToGeodetic(x0 + dx, y0 + dy, z0 + dz)
    }

    companion object {
        /** A frame centred on the middle of a set of positions (safe across ±180°). */
        fun centredOn(lats: List<Double>, lons: List<Double>): LocalFrame {
            require(lats.isNotEmpty() && lats.size == lons.size) {
                "need one or more positions, with as many latitudes as longitudes"
            }
            val lat0 = lats.sum() / lats.size
            // Average longitudes relative to the first, so a set straddling ±180°
            // averages to a point among them rather than to the far side of the
            // Earth. mod(), not %: see the comment on wrap180().
            val ref = lons[0]
            val offset = lons.sumOf { lon -> wrap180(lon - ref) } / lons.size
            val lon0 = wrap180(ref + offset)
            return LocalFrame(lat0, lon0)
        }

        /**
         * Wraps an angle in degrees into [-180, 180). Python's
         * `(a + 180) % 360 - 180`. In Kotlin `%` keeps the sign of the left
         * side (-190 % 360 is -190), but `mod` keeps the sign of the right
         * side like Python's `%` (-190.mod(360.0) is 170).
         */
        private fun wrap180(degrees: Double): Double = (degrees + 180).mod(360.0) - 180
    }
}
