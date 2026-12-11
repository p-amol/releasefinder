/*
 * Showing a fix: positions as text, and advice for the next survey. A port
 * of format_lat, format_lon, horizontal_distances_m and radius_advice in
 * python/src/releasefinder/app.py. See chapter 17 of the guide.
 */
package io.github.pamol.releasefinder.core

import java.math.BigDecimal
import java.math.RoundingMode
import java.util.Locale
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.hypot
import kotlin.math.sqrt

const val GOOD_RADIUS = 1.5 // survey radius, as a multiple of the depth, worth steaming to

/** A latitude as 0.008671°S: six decimals (about 0.1 m) and a hemisphere letter. */
fun formatLat(lat: Double): String = "${fixed(abs(lat), 6)}°${if (lat >= 0) "N" else "S"}"

/** A longitude as 77.375983°E. */
fun formatLon(lon: Double): String = "${fixed(abs(lon), 6)}°${if (lon >= 0) "E" else "W"}"

/**
 * A latitude in degrees and minutes, 0°00.2170'N: four decimals of a minute
 * (about 0.2 m), like six of a degree. Python: format_lat_dm().
 */
fun formatLatDm(lat: Double): String = degreesMinutes(lat, "N", "S")

/** A longitude in degrees and minutes, 77°21.7668'E. */
fun formatLonDm(lon: Double): String = degreesMinutes(lon, "E", "W")

/** Whole degrees, minutes, and whether north or east (rather than south or west). */
data class DegreesMinutes(val degrees: Int, val minutes: Double, val positive: Boolean)

/**
 * Decimal degrees split into whole degrees and minutes: -0.5 is (0, 30.0,
 * false), half a degree south or west. The minutes are rounded to four
 * decimals (about 0.2 m), the precision the app shows. Python:
 * split_degrees_minutes().
 */
fun splitDegreesMinutes(value: Double): DegreesMinutes {
    // Round the minutes first, so that 59.99999' becomes the next degree.
    // BigDecimal(x) is the double's exact value, rounded as Python's round().
    val total = BigDecimal(abs(value) * 60).setScale(4, RoundingMode.HALF_EVEN).toDouble()
    val degrees = floor(total / 60).toInt()
    return DegreesMinutes(degrees, total - degrees * 60, value >= 0)
}

private fun degreesMinutes(value: Double, positive: String, negative: String): String {
    val (degrees, minutes, isPositive) = splitDegreesMinutes(value)
    return "$degrees°${String.format(Locale.ROOT, "%07.4f", minutes)}'${if (isPositive) positive else negative}"
}

/** Horizontal distance (m) from the release to each ship position. */
fun horizontalDistancesM(fix: Fix, lats: List<Double>, lons: List<Double>): List<Double> {
    val frame = LocalFrame(fix.lat, fix.lon)
    return lats.zip(lons) { lat, lon ->
        val (east, north) = frame.toLocal(lat, lon)
        hypot(east, north)
    }
}

/**
 * A note for next time when the ships were mostly close to the release,
 * or null. Uses the median ship distance, so one deliberate range from
 * overhead does not set it off.
 *
 * A range error moves the position by about slant / horizontal distance
 * times as much, sqrt(1 + (depth / distance)²): large when the ships stay
 * close (see the Survey guidance).
 */
fun radiusAdvice(fix: Fix, lats: List<Double>, lons: List<Double>): String? {
    val distances = horizontalDistancesM(fix, lats, lons).sorted()
    val n = distances.size
    val median = (distances[(n - 1) / 2] + distances[n / 2]) / 2
    val ratio = median / fix.depthM
    if (ratio >= GOOD_RADIUS) return null
    val magnification = if (ratio > 0) sqrt(1 + 1 / (ratio * ratio)) else Double.POSITIVE_INFINITY
    val good = sqrt(1 + 1 / (GOOD_RADIUS * GOOD_RADIUS))
    return "The ships were typically ${fixed(ratio, 1)} times the depth from the release " +
        "(horizontally), so each range error moved the position about " +
        "${fixed(magnification, 1)} times as far. From ${general(GOOD_RADIUS)} times the depth or " +
        "more it would be about ${fixed(good, 1)} times. See Survey guidance on the Survey tab."
}
