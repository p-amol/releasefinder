/*
 * What the survey map shows, as numbers: a port of the geometry in
 * survey_map, _degree_ticks and _ellipse_points
 * (python/src/releasefinder/plot.py). The app draws it (SurveyMap.kt); this
 * file has no drawing in it, so it is tested on the computer. See chapter 18.
 *
 * Everything is in metres east and north of the fix, so range circles are
 * round on the ground at any latitude and across the ±180° meridian; only
 * the grid lines are placed at round degrees.
 */
package io.github.pamol.releasefinder.core

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.log10
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.roundToLong
import kotlin.math.sin
import kotlin.math.sqrt

/** A point on the map, in metres east and north of the fix. */
data class MapPoint(val east: Double, val north: Double)

/** A grid line at [positionM] metres from the fix, labelled in degrees. */
data class Tick(val positionM: Double, val label: String)

/** Everything the survey map draws. */
class SurveyMapData(
    /** Ship positions. */
    val ships: List<MapPoint>,
    /**
     * Horizontal radius of each range circle: the true distance (range /
     * sound-speed factor) seen from above, at the fix's depth. Null if the
     * range is shorter than the depth (possible with noise when nearly
     * overhead).
     */
    val radiiM: List<Double?>,
    val alternative: MapPoint?,
    val anchor: MapPoint?,
    /** The square to show: [centre] ± [halfSizeM] in both directions. */
    val centre: MapPoint,
    val halfSizeM: Double,
    /** Grid lines at round longitudes (along east) and latitudes (along north). */
    val eastTicks: List<Tick>,
    val northTicks: List<Tick>,
    /** The 95% error ellipse, for the inset; null if the position is not determined. */
    val ellipse: ErrorEllipse?,
    /** Its outline, in metres from the fix (empty if [ellipse] is null). */
    val ellipseOutline: List<MapPoint>,
)

/** The map of a survey and its fix. Python: survey_map(). */
fun surveyMapData(
    lats: List<Double>,
    lons: List<Double>,
    slantRangesM: List<Double>,
    fix: Fix,
    anchor: Pair<Double, Double>? = null,
    rangeSigmaM: Double = 5.0,
): SurveyMapData {
    val frame = LocalFrame(fix.lat, fix.lon)
    val ships = lats.zip(lons) { lat, lon -> frame.toLocal(lat, lon).let { MapPoint(it.east, it.north) } }
    val radii = slantRangesM.map { slant ->
        val r = slant / fix.soundSpeedFactor
        if (r > fix.depthM) sqrt(r * r - fix.depthM * fix.depthM) else null
    }
    val alternative = fix.alternative?.let { frame.toLocal(it.lat, it.lon) }?.let { MapPoint(it.east, it.north) }
    val anchorPoint = anchor?.let { (lat, lon) -> frame.toLocal(lat, lon) }?.let { MapPoint(it.east, it.north) }

    // Equal metres in both directions; frame the ships and the fix.
    val points = ships + MapPoint(0.0, 0.0)
    val (eLo, eHi) = points.minOf { it.east } to points.maxOf { it.east }
    val (nLo, nHi) = points.minOf { it.north } to points.maxOf { it.north }
    val half = max(max(eHi - eLo, nHi - nLo), 1000.0) / 2 * 1.35
    val centre = MapPoint((eHi + eLo) / 2, (nHi + nLo) / 2)

    val ellipse = fix.errorEllipse(rangeSigmaM).takeIf { it.semiMajorM.isFinite() }
    return SurveyMapData(
        ships = ships,
        radiiM = radii,
        alternative = alternative,
        anchor = anchorPoint,
        centre = centre,
        halfSizeM = half,
        eastTicks = degreeTicks(frame, centre.east - half, centre.east + half, alongEast = true),
        northTicks = degreeTicks(frame, centre.north - half, centre.north + half, alongEast = false),
        ellipse = ellipse,
        ellipseOutline = ellipse?.let { ellipsePoints(it) }.orEmpty(),
    )
}

/**
 * Grid lines at round latitudes or longitudes between [loM] and [hiM] metres
 * from the fix, with their labels. Python: _degree_ticks().
 */
fun degreeTicks(frame: LocalFrame, loM: Double, hiM: Double, alongEast: Boolean): List<Tick> {
    val ticks = if (alongEast) {
        val lonLo = frame.toGeographic(loM, 0.0).lon
        val lonHi = frame.toGeographic(hiM, 0.0).lon
        // Unwrap across the ±180 meridian so the range is increasing.
        val span = (lonHi - lonLo).mod(360.0)
        niceTicks(lonLo, lonLo + span).map { v ->
            val wrapped = (v + 180).mod(360.0) - 180
            val label = if (abs(abs(wrapped) - 180) < 1e-9) "180°" else "${fixed(abs(wrapped), 4)}°${if (wrapped >= 0) "E" else "W"}"
            Tick(frame.toLocal(frame.lat0, v).east, label)
        }
    } else {
        val latLo = frame.toGeographic(0.0, loM).lat
        val latHi = frame.toGeographic(0.0, hiM).lat
        niceTicks(latLo, latHi).map { v ->
            Tick(frame.toLocal(v, frame.lon0).north, "${fixed(abs(v), 4)}°${if (v >= 0) "N" else "S"}")
        }
    }
    return ticks.filter { it.positionM in loM..hiM }
}

/**
 * Round values from [lo] to [hi], at most [maxIntervals] steps apart, with
 * steps of 1, 2, 2.5 or 5 times a power of ten. Matplotlib's MaxNLocator,
 * which the Python uses, works much the same way but also allows steps
 * such as 0.008, so the grid lines may sit at different (equally round)
 * degrees: cosmetic only.
 */
fun niceTicks(lo: Double, hi: Double, maxIntervals: Int = 5): List<Double> {
    val raw = (hi - lo) / maxIntervals
    val magnitude = 10.0.pow(floor(log10(raw)))
    val step = listOf(1.0, 2.0, 2.5, 5.0, 10.0).map { it * magnitude }.first { it >= raw * (1 - 1e-9) }
    val first = ceil(lo / step - 1e-9).roundToLong()
    val last = floor(hi / step + 1e-9).roundToLong()
    // Multiples of the step, so 0.1 + 0.2 rounding errors do not build up.
    return (first..last).map { it * step }
}

/** Outline of an error ellipse, as (east, north) offsets in metres. Python: _ellipse_points(). */
fun ellipsePoints(ellipse: ErrorEllipse, n: Int = 120): List<MapPoint> {
    val a = ellipse.semiMajorM
    val b = ellipse.semiMinorM
    val az = Math.toRadians(ellipse.azimuthDeg)
    // Long axis along the azimuth (clockwise from north).
    val major = MapPoint(sin(az), cos(az))
    val minor = MapPoint(cos(az), -sin(az))
    return List(n) { i ->
        val t = 2 * PI * i / (n - 1)
        MapPoint(
            a * cos(t) * major.east + b * sin(t) * minor.east,
            a * cos(t) * major.north + b * sin(t) * minor.north,
        )
    }
}
