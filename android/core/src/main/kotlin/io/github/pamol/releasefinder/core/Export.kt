/*
 * The results as a CSV file, as the Streamlit app's "Download results as
 * CSV" writes it: a port of export_table in python/src/releasefinder/app.py,
 * same columns, one row. See chapter 19 of the guide.
 */
package io.github.pamol.releasefinder.core

import java.math.BigDecimal

/** The export's file name, as in the Streamlit app. */
const val EXPORT_FILE_NAME = "release_position.csv"

/** The export's columns, in order. */
val EXPORT_COLUMNS = listOf(
    "Latitude", "Longitude", "Depth (m)", "Depth fitted", "Sound-speed factor",
    "RMS misfit (m)", "Range error assumed (m)", "95% ellipse semi-major (m)",
    "95% ellipse semi-minor (m)", "95% ellipse azimuth (deg)", "Warnings",
)

/**
 * The fix as CSV text: a header line and one line of values, at full
 * precision. Python: export_table(...).to_csv(index=False).
 */
fun exportCsv(fix: Fix, rangeSigmaM: Double): String {
    val ellipse = fix.errorEllipse(rangeSigmaM)
    val values = listOf(
        number(fix.lat), number(fix.lon), number(fix.depthM),
        // pandas writes Python's True and False.
        if (fix.depthFitted) "True" else "False",
        number(fix.soundSpeedFactor), number(fix.rmsM), number(rangeSigmaM),
        number(ellipse.semiMajorM), number(ellipse.semiMinorM), number(ellipse.azimuthDeg),
        geometryWarnings(fix, rangeSigmaM).joinToString("; ") { it.code },
    )
    // Line ends are \n, as pandas writes them; no field needs quotes (codes
    // have no commas).
    return EXPORT_COLUMNS.joinToString(",") + "\n" + values.joinToString(",") + "\n"
}

/**
 * A number at full precision without an exponent: 0.0003617, not 3.617E-4
 * as Kotlin's toString() writes small numbers. Not-a-number and infinity
 * are written as pandas writes them (empty, and inf).
 */
private fun number(x: Double): String = when {
    x.isNaN() -> ""
    x.isInfinite() -> if (x > 0) "inf" else "-inf"
    else -> BigDecimal(x.toString()).toPlainString()
}
