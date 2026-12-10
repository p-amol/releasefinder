package io.github.pamol.releasefinder.core

import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** Ship positions and their exact slant ranges (metres) to a known release. */
class ExactSurvey(val lats: List<Double>, val lons: List<Double>, val rangesM: List<Double>)

/**
 * Ships spread evenly round a release at ([lat], [lon]) and [depthM], at the
 * given horizontal distances (as multiples of the depth), the first due
 * north, with exact ranges computed in ECEF, independently of the solver.
 * Python: ring_fix() in test_app.py.
 */
fun exactRing(radiusRatios: List<Double>, depthM: Double = 4744.0, lat: Double = 0.0, lon: Double = 77.36): ExactSurvey {
    val frame = LocalFrame(lat, lon)
    val release = geodeticToEcef(lat, lon, -depthM)
    val lats = mutableListOf<Double>()
    val lons = mutableListOf<Double>()
    val ranges = mutableListOf<Double>()
    for ((i, ratio) in radiusRatios.withIndex()) {
        val bearing = Math.toRadians(360.0 * i / radiusRatios.size)
        val ship = frame.toGeographic(ratio * depthM * sin(bearing), ratio * depthM * cos(bearing))
        val s = geodeticToEcef(ship.lat, ship.lon)
        lats += ship.lat
        lons += ship.lon
        ranges += sqrt((s.x - release.x) * (s.x - release.x) + (s.y - release.y) * (s.y - release.y) + (s.z - release.z) * (s.z - release.z))
    }
    return ExactSurvey(lats, lons, ranges)
}
