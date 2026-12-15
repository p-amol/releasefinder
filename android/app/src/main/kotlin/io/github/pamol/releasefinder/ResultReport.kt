/*
 * What the Result tab shows, worked out from a SurveyForm in plain Kotlin
 * (no Android), so it is unit-tested like SurveyForm. The texts are those of
 * show_results in python/src/releasefinder/app.py. See chapter 17.
 */
package io.github.pamol.releasefinder

import io.github.pamol.releasefinder.core.Fix
import io.github.pamol.releasefinder.core.LocalFrame
import io.github.pamol.releasefinder.core.exportCsv
import io.github.pamol.releasefinder.core.SurveyMapData
import io.github.pamol.releasefinder.core.fixed
import io.github.pamol.releasefinder.core.formatLat
import io.github.pamol.releasefinder.core.formatLatDm
import io.github.pamol.releasefinder.core.formatLon
import io.github.pamol.releasefinder.core.formatLonDm
import io.github.pamol.releasefinder.core.general
import io.github.pamol.releasefinder.core.geometryWarnings
import io.github.pamol.releasefinder.core.locate
import io.github.pamol.releasefinder.core.parseDecimal
import io.github.pamol.releasefinder.core.radiusAdvice
import io.github.pamol.releasefinder.core.surveyMapData
import kotlin.math.abs
import kotlin.math.hypot

/** The result for the survey as it is now: not ready, failed, or located. */
sealed interface Outcome {
    /** The Survey tab is not complete yet; [reasons] say what to fix. */
    data class NotReady(val reasons: List<String>) : Outcome

    /** The solver could not work with these ranges. */
    data class Failed(val message: String) : Outcome

    class Located(val report: ResultReport) : Outcome
}

/** One line of the per-ship table: measured and predicted range, and the misfit. */
data class ShipLine(val ship: String, val measuredKm: String, val predictedKm: String, val misfitM: String)

/** Everything the Result tab shows after a successful fix, as text. */
class ResultReport(
    val fix: Fix,
    val latitude: String,
    val longitude: String,
    /** The same position in degrees and minutes, as GPS units show it. */
    val latitudeDm: String,
    val longitudeDm: String,
    /** "Depth (fitted)" or "Depth (given)". */
    val depthLabel: String,
    val depth: String,
    val rms: String,
    val anchorDistance: String?,
    /** Uncertainties, warnings and advice, in the Streamlit app's order. */
    val notices: List<Notice>,
    val ships: List<ShipLine>,
    /** What the map draws. */
    val map: SurveyMapData,
    val rangeSigmaM: Double,
    /** The results as CSV, as the Streamlit app exports them. */
    val csv: String,
) {
    /** A one-line summary, sent as the message text when the CSV is shared. */
    val summary: String
        get() = "Release position $latitude $longitude ($latitudeDm $longitudeDm), " +
            "${depthLabel.lowercase()} $depth, RMS misfit $rms."
}

/** Locate the release from the form, if it is complete. Python: main() and show_results(). */
fun SurveyForm.locate(): Outcome {
    val reasons = listOfNotNull(
        rowCountWarning(),
        depthError()?.let { "Release depth: $it" },
        rangeSigmaError()?.let { "Typical range error: $it" },
        anchorLatError()?.let { "Anchor latitude: $it" },
        anchorLonError()?.let { "Anchor longitude: $it" },
    )
    if (reasons.isNotEmpty()) return Outcome.NotReady(reasons)

    val stations = stations()
    val lats = stations.map { it.lat }
    val lons = stations.map { it.lon }
    val rangesM = stations.map { it.slantRangeKm * 1000 }
    val sigma = parseDecimal(rangeSigmaM)!!
    val fix = try {
        locate(lats, lons, rangesM, parseDecimal(depthM)!!, fitDepth = fitDepth, fitSoundSpeed = fitSoundSpeed)
    } catch (e: IllegalArgumentException) {
        return Outcome.Failed("Error in calculation: ${e.message}")
    }
    val anchor = anchor()
    return Outcome.Located(resultReport(fix, lats, lons, rangesM, anchor, sigma, leftOutCount()))
}

/** The texts for a fix. Python: show_results() and results_table(). */
fun resultReport(
    fix: Fix,
    lats: List<Double>,
    lons: List<Double>,
    rangesM: List<Double>,
    anchor: Pair<Double, Double>?,
    rangeSigmaM: Double,
    leftOut: Int = 0,
): ResultReport {
    val notices = mutableListOf<Notice>()
    fun info(text: String) = notices.add(Notice(Notice.Kind.INFO, text))
    fun warning(text: String) = notices.add(Notice(Notice.Kind.WARNING, text))

    if (leftOut > 0) {
        warning("$leftOut ${if (leftOut == 1) "row is" else "rows are"} left out (see the Survey tab).")
    }
    if (fix.depthFitted) {
        info("Fitted depth: ${fixed(fix.depthM, 0)} m ± ${fixed(1.96 * fix.depthSigmaM(rangeSigmaM), 0)} m (95%).")
    }
    if (fix.soundSpeedFitted) {
        val k = fix.soundSpeedFactor
        info(
            "Sound-speed factor k = ${fixed(k, 4)} ± ${fixed(1.96 * fix.soundSpeedSigma(rangeSigmaM), 4)} " +
                "(95%): measured ranges are ${fixed(abs(k - 1) * 100, 2)}% ${if (k > 1) "long" else "short"}. " +
                "If the deck unit assumed 1500 m/s, the mean sound speed was about ${fixed(1500 / k, 0)} m/s.",
        )
    }
    val ellipse = fix.errorEllipse(rangeSigmaM)
    if (ellipse.semiMajorM.isFinite()) {
        info(
            "95% error ellipse (for ${general(rangeSigmaM)} m range errors): " +
                "${fixed(2 * ellipse.semiMajorM, 0)} m by ${fixed(2 * ellipse.semiMinorM, 0)} m, " +
                "long axis towards ${fixed(ellipse.azimuthDeg, 0)}°.",
        )
    } else {
        notices += Notice(Notice.Kind.ERROR, "The ranges do not determine the position in every direction.")
    }
    if (!fix.converged) {
        warning("The solver stopped before settling on a position; treat the result with caution.")
    }
    geometryWarnings(fix, rangeSigmaM).forEach { warning(it.message) }
    radiusAdvice(fix, lats, lons)?.let { info(it) }

    val anchorDistance = anchor?.let { (lat, lon) ->
        val (east, north) = LocalFrame(lat, lon).toLocal(fix.lat, fix.lon)
        "${fixed(hypot(east, north), 0)} m"
    }
    return ResultReport(
        fix = fix,
        latitude = formatLat(fix.lat),
        longitude = formatLon(fix.lon),
        latitudeDm = formatLatDm(fix.lat),
        longitudeDm = formatLonDm(fix.lon),
        depthLabel = if (fix.depthFitted) "Depth (fitted)" else "Depth (given)",
        depth = "${fixed(fix.depthM, 0)} m",
        rms = "${fixed(fix.rmsM, 1)} m",
        anchorDistance = anchorDistance,
        notices = notices,
        ships = rangesM.indices.map { i ->
            ShipLine(
                ship = "${i + 1}",
                measuredKm = fixed(rangesM[i] / 1000, 3),
                predictedKm = fixed((rangesM[i] - fix.residualsM[i]) / 1000, 3),
                misfitM = fixed(fix.residualsM[i], 1).let { if (it == "-0.0") "0.0" else it },
            )
        },
        map = surveyMapData(lats, lons, rangesM, fix, anchor, rangeSigmaM),
        rangeSigmaM = rangeSigmaM,
        csv = exportCsv(fix, rangeSigmaM),
    )
}
