/*
 * What the Survey tab holds, and the rules about it, in plain Kotlin: no
 * Android and no Compose, so it is tested on the computer like core. The
 * screen (SurveyScreen.kt) only draws a SurveyForm and asks for a new one
 * when the user changes something. See chapter 16 of the guide.
 *
 * Fields hold text, not numbers: what the user typed is kept exactly, even
 * when it is not a number yet ("-0." on the way to "-0.5"). The text is
 * checked, with the Streamlit app's messages, by checkRows in core.
 */
package io.github.pamol.releasefinder

import io.github.pamol.releasefinder.core.COLUMNS
import io.github.pamol.releasefinder.core.EXAMPLE_DEPTH_M
import io.github.pamol.releasefinder.core.OLD_DEPTH_COLUMN
import io.github.pamol.releasefinder.core.Station
import io.github.pamol.releasefinder.core.SurveyFile
import io.github.pamol.releasefinder.core.checkRows
import io.github.pamol.releasefinder.core.describeProblems
import io.github.pamol.releasefinder.core.loadExampleData
import io.github.pamol.releasefinder.core.parseCoordinate
import io.github.pamol.releasefinder.core.parseDecimal
import java.math.BigDecimal
import kotlin.math.max
import kotlin.math.roundToLong

/** One row of the ship table: the ship's position and the slant range, as typed. */
data class RowText(val lat: String = "", val lon: String = "", val rangeKm: String = "")

/** A message about the last file opened. */
data class Notice(val kind: Kind, val text: String) {
    enum class Kind { INFO, WARNING, ERROR }
}

/** Everything on the Survey tab. Immutable: a change makes a new SurveyForm. */
data class SurveyForm(
    val rows: List<RowText>,
    /** Depth of the release below the transducer, in metres. */
    val depthM: String,
    val fitDepth: Boolean = false,
    /** Typical random error of one slant range, in metres. */
    val rangeSigmaM: String = "5",
    val fitSoundSpeed: Boolean = false,
    val anchorOn: Boolean = false,
    val anchorLat: String = "",
    val anchorLon: String = "",
    /** What opening the last file said (skipped rows, errors, the depth it set). */
    val notices: List<Notice> = emptyList(),
) {
    fun withRow(index: Int, row: RowText) = copy(rows = rows.toMutableList().also { it[index] = row })

    fun withNewRow() = copy(rows = rows + RowText())

    fun withoutRow(index: Int) = copy(rows = rows.filterIndexed { i, _ -> i != index })

    /** The table as core's checkRows wants it: column name to cell text. */
    private fun table(): List<Map<String, String>> =
        rows.map { mapOf(COLUMNS[0] to it.lat, COLUMNS[1] to it.lon, COLUMNS[2] to it.rangeKm) }

    /** The rows that can be used, as numbers. */
    fun stations(): List<Station> = checkRows(table()).kept.map { it.value }

    /** How many filled-in rows are left out. */
    fun leftOutCount(): Int = checkRows(table()).problems.size

    /** Which rows are left out and why, or null if none are. Python: main(). */
    fun rowProblems(): String? {
        val problems = checkRows(table()).problems
        if (problems.isEmpty()) return null
        return "These rows are left out:\n\n" + describeProblems(problems) { "Row ${it + 1}" }
    }

    /** Usable rows needed: one more than the unknowns, and at least 3. */
    val neededRows: Int
        get() = max(3, 2 + (if (fitDepth) 1 else 0) + (if (fitSoundSpeed) 1 else 0) + 1)

    /** A warning if there are too few usable rows for the chosen options. */
    fun rowCountWarning(): String? =
        if (stations().size < neededRows) "At least $neededRows complete rows are needed with these options." else null

    fun depthError(): String? = numberError(depthM, 1.0, Double.MAX_VALUE, "at least 1 m")

    fun rangeSigmaError(): String? = numberError(rangeSigmaM, 0.1, Double.MAX_VALUE, "at least 0.1 m")

    fun anchorLatError(): String? = if (anchorOn) coordinateError(anchorLat, -90.0, 90.0, "between -90 and 90") else null

    fun anchorLonError(): String? = if (anchorOn) coordinateError(anchorLon, -180.0, 180.0, "between -180 and 180") else null

    /** The anchor-drop position in decimal degrees, if it is switched on and valid. */
    fun anchor(): Pair<Double, Double>? {
        if (!anchorOn || anchorLatError() != null || anchorLonError() != null) return null
        return Pair(parseCoordinate(anchorLat).value!!, parseCoordinate(anchorLon).value!!)
    }

    /**
     * The form after opening a survey file. A usable file
     * replaces the rows (and the depth, if the file has the old per-row
     * depth column); an unusable one leaves them as they were. Either way
     * the file's messages are shown.
     */
    fun withFile(file: SurveyFile): SurveyForm {
        val notices = file.warnings.map { Notice(Notice.Kind.WARNING, it) } +
            file.errors.map { Notice(Notice.Kind.ERROR, it) }
        if (file.stations == null) return copy(notices = notices)
        val oldDepth = file.oldDepthM
        return copy(
            // As written in the file: degrees and minutes stay degrees and minutes.
            rows = file.texts.map { (lat, lon, range) -> RowText(lat, lon, range) },
            depthM = if (oldDepth != null) plain(oldDepth.roundToLong().toDouble()) else depthM,
            notices = notices + listOfNotNull(
                oldDepth?.let {
                    Notice(
                        Notice.Kind.INFO,
                        "Release depth set to ${it.roundToLong()} m from the file's '$OLD_DEPTH_COLUMN' column.",
                    )
                },
            ),
        )
    }

    /**
     * The form as a list of strings, so Android can keep it while the app
     * is in the background (see rememberSaveable in SurveyScreen.kt).
     * [fromStrings] reads it back.
     */
    fun toStrings(): ArrayList<String> {
        val out = arrayListOf(
            depthM, fitDepth.toString(), rangeSigmaM, fitSoundSpeed.toString(),
            anchorOn.toString(), anchorLat, anchorLon,
        )
        out += rows.size.toString()
        rows.forEach { out += listOf(it.lat, it.lon, it.rangeKm) }
        out += notices.size.toString()
        notices.forEach { out += listOf(it.kind.name, it.text) }
        return out
    }

    companion object {
        /** The example survey, as the Streamlit app starts with. */
        fun example() = SurveyForm(
            rows = loadExampleData().map { RowText(plain(it.lat), plain(it.lon), plain(it.slantRangeKm)) },
            depthM = plain(EXAMPLE_DEPTH_M),
        )

        /** An empty table with room for the three rows a fix needs. */
        fun empty() = SurveyForm(rows = List(3) { RowText() }, depthM = "4000")

        fun fromStrings(s: List<String>): SurveyForm {
            var i = 0
            fun next() = s[i++]
            val form = SurveyForm(
                rows = emptyList(),
                depthM = next(), fitDepth = next().toBoolean(), rangeSigmaM = next(),
                fitSoundSpeed = next().toBoolean(), anchorOn = next().toBoolean(),
                anchorLat = next(), anchorLon = next(),
            )
            val rows = List(next().toInt()) { RowText(next(), next(), next()) }
            val notices = List(next().toInt()) { Notice(Notice.Kind.valueOf(next()), next()) }
            return form.copy(rows = rows, notices = notices)
        }
    }
}

/** A number as text without a needless ".0" or exponent: 4744, -0.008671. */
fun plain(x: Double): String = BigDecimal(x.toString()).stripTrailingZeros().toPlainString()

/** Why [text] is not a position from [lo] to [hi] degrees, in either format, or null if it is. */
private fun coordinateError(text: String, lo: Double, hi: Double, range: String): String? {
    if (text.isBlank()) return "Required"
    val coordinate = parseCoordinate(text)
    val value = coordinate.value ?: return coordinate.reason
    return if (value in lo..hi) null else "Must be $range"
}

/** Why [text] is not an acceptable number from [lo] to [hi], or null if it is. */
private fun numberError(text: String, lo: Double, hi: Double, range: String): String? {
    if (text.isBlank()) return "Required"
    val value = parseDecimal(text) ?: return "Not a number"
    return if (value in lo..hi) null else "Must be $range"
}
