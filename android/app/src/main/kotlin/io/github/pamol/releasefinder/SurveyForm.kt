/*
 * What the Survey tab holds, and the rules about it, in plain Kotlin: no
 * Android and no Compose, so it is tested on the computer like core. The
 * screen (SurveyScreen.kt) only draws a SurveyForm and asks for a new one
 * when the user changes something. See chapter 16 of the guide.
 *
 * Fields hold text, not numbers: what the user typed is kept exactly, even
 * when it is not a number yet ("-0." on the way to "-0.5"). The text is
 * checked, with the Streamlit app's messages, by checkRows in core.
 *
 * Positions are typed in one of two formats ([PositionFormat]): decimal
 * degrees in one field, or degrees and minutes in two fields with a
 * hemisphere. Each position has fields for both; only those of the current
 * format are used, and switching converts them (see [SurveyForm.withFormat]).
 */
package io.github.pamol.releasefinder

import io.github.pamol.releasefinder.core.COLUMNS
import io.github.pamol.releasefinder.core.Coordinate
import io.github.pamol.releasefinder.core.DM_COLUMNS
import io.github.pamol.releasefinder.core.DmText
import io.github.pamol.releasefinder.core.EXAMPLE_DEPTH_M
import io.github.pamol.releasefinder.core.OLD_DEPTH_COLUMN
import io.github.pamol.releasefinder.core.PositionFormat
import io.github.pamol.releasefinder.core.Station
import io.github.pamol.releasefinder.core.SurveyFile
import io.github.pamol.releasefinder.core.checkRows
import io.github.pamol.releasefinder.core.decimalText
import io.github.pamol.releasefinder.core.degreesMinutesTexts
import io.github.pamol.releasefinder.core.describeProblems
import io.github.pamol.releasefinder.core.joinDegreesMinutes
import io.github.pamol.releasefinder.core.loadExampleData
import io.github.pamol.releasefinder.core.parseCoordinate
import io.github.pamol.releasefinder.core.parseDecimal
import io.github.pamol.releasefinder.core.positionFormat
import java.math.BigDecimal
import kotlin.math.max
import kotlin.math.roundToLong

/**
 * One row of the ship table: the ship's position and the slant range, as
 * typed. [lat] and [lon] hold decimal degrees, [latDm] and [lonDm] degrees
 * and minutes; the form's format says which are in use.
 */
data class RowText(
    val lat: String = "",
    val lon: String = "",
    val rangeKm: String = "",
    val latDm: DmText = DmText(),
    val lonDm: DmText = DmText(),
)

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
    /** How positions are typed: decimal degrees, or degrees, minutes and hemisphere. */
    val format: PositionFormat = PositionFormat.DECIMAL,
    val anchorLatDm: DmText = DmText(),
    val anchorLonDm: DmText = DmText(),
    /** What opening the last file said (skipped rows, errors, the depth it set). */
    val notices: List<Notice> = emptyList(),
) {
    fun withRow(index: Int, row: RowText) = copy(rows = rows.toMutableList().also { it[index] = row })

    /** A new row on the same hemispheres as the last, so a southern survey need not toggle each. */
    fun withNewRow(): SurveyForm {
        val last = rows.lastOrNull() ?: RowText()
        return copy(rows = rows + RowText(latDm = DmText(positive = last.latDm.positive), lonDm = DmText(positive = last.lonDm.positive)))
    }

    /**
     * The form with positions typed in [newFormat], every position converted
     * from the current format: rows and the anchor-drop position.
     */
    fun withFormat(newFormat: PositionFormat): SurveyForm {
        if (newFormat == format) return this
        return if (newFormat == PositionFormat.DEGREES_MINUTES) {
            copy(
                format = newFormat,
                rows = rows.map { it.copy(latDm = degreesMinutesTexts(it.lat), lonDm = degreesMinutesTexts(it.lon)) },
                anchorLatDm = degreesMinutesTexts(anchorLat),
                anchorLonDm = degreesMinutesTexts(anchorLon),
            )
        } else {
            copy(
                format = newFormat,
                rows = rows.map { it.copy(lat = decimalText(it.latDm), lon = decimalText(it.lonDm)) },
                anchorLat = decimalText(anchorLatDm),
                anchorLon = decimalText(anchorLonDm),
            )
        }
    }

    fun withoutRow(index: Int) = copy(rows = rows.filterIndexed { i, _ -> i != index })

    /** The example survey's rows and depth, in this form's position format. */
    fun withExample(): SurveyForm {
        val example = example()
        return withFormat(PositionFormat.DECIMAL)
            .copy(rows = example.rows, depthM = example.depthM, notices = emptyList())
            .withFormat(format)
    }

    /** An empty table, keeping the depth, the options and the format. */
    fun cleared() = copy(rows = empty().rows, notices = emptyList())

    /** The table as core's checkRows wants it: column name to cell text, in the current format. */
    private fun table(): List<Map<String, String>> = rows.map {
        when (format) {
            PositionFormat.DECIMAL -> mapOf(COLUMNS[0] to it.lat, COLUMNS[1] to it.lon, COLUMNS[2] to it.rangeKm)
            PositionFormat.DEGREES_MINUTES -> DM_COLUMNS.zip(
                listOf(
                    it.latDm.degrees, it.latDm.minutes, if (it.latDm.positive) "N" else "S",
                    it.lonDm.degrees, it.lonDm.minutes, if (it.lonDm.positive) "E" else "W",
                    it.rangeKm,
                ),
            ).toMap()
        }
    }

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

    fun anchorLatError(): String? =
        if (anchorOn) coordinateError(anchorValue(anchorLat, anchorLatDm), -90.0, 90.0, "between -90 and 90") else null

    fun anchorLonError(): String? =
        if (anchorOn) coordinateError(anchorValue(anchorLon, anchorLonDm), -180.0, 180.0, "between -180 and 180") else null

    /** The anchor-drop position in decimal degrees, if it is switched on and valid. */
    fun anchor(): Pair<Double, Double>? {
        if (!anchorOn || anchorLatError() != null || anchorLonError() != null) return null
        return Pair(anchorValue(anchorLat, anchorLatDm)!!.value!!, anchorValue(anchorLon, anchorLonDm)!!.value!!)
    }

    /** An anchor coordinate read in the current format, or null if its fields are empty. */
    private fun anchorValue(decimal: String, dm: DmText): Coordinate? = when (format) {
        PositionFormat.DECIMAL -> if (decimal.isBlank()) null else parseCoordinate(decimal)
        PositionFormat.DEGREES_MINUTES ->
            if (dm.degrees.isBlank() && dm.minutes.isBlank()) null else joinDegreesMinutes(dm.degrees, dm.minutes, dm.positive)
    }

    /**
     * The form after opening a survey file. A usable file
     * replaces the rows (and the depth, if the file has the old per-row
     * depth column); an unusable one leaves them as they were. Either way
     * the file's messages are shown. The form switches to degrees and
     * minutes if every position in the file is written that way, otherwise
     * to decimal degrees.
     */
    fun withFile(file: SurveyFile): SurveyForm {
        val notices = file.warnings.map { Notice(Notice.Kind.WARNING, it) } +
            file.errors.map { Notice(Notice.Kind.ERROR, it) }
        if (file.stations == null) return copy(notices = notices)
        val oldDepth = file.oldDepthM
        val fileFormat = positionFormat(file.texts.flatMap { (lat, lon, _) -> listOf(lat, lon) })
        // The rows go in as decimal-degree text, as written in the file, and
        // are then converted (keeping degrees and minutes as written).
        return withFormat(PositionFormat.DECIMAL).copy(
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
        ).withFormat(fileFormat)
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
            format.name, *dmStrings(anchorLatDm), *dmStrings(anchorLonDm),
        )
        out += rows.size.toString()
        rows.forEach { out += listOf(it.lat, it.lon, it.rangeKm, *dmStrings(it.latDm), *dmStrings(it.lonDm)) }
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
            fun nextDm() = DmText(next(), next(), next().toBoolean())
            val form = SurveyForm(
                rows = emptyList(),
                depthM = next(), fitDepth = next().toBoolean(), rangeSigmaM = next(),
                fitSoundSpeed = next().toBoolean(), anchorOn = next().toBoolean(),
                anchorLat = next(), anchorLon = next(),
                format = PositionFormat.valueOf(next()), anchorLatDm = nextDm(), anchorLonDm = nextDm(),
            )
            val rows = List(next().toInt()) { RowText(next(), next(), next(), nextDm(), nextDm()) }
            val notices = List(next().toInt()) { Notice(Notice.Kind.valueOf(next()), next()) }
            return form.copy(rows = rows, notices = notices)
        }
    }
}

private fun dmStrings(dm: DmText) = arrayOf(dm.degrees, dm.minutes, dm.positive.toString())

/** A number as text without a needless ".0" or exponent: 4744, -0.008671. */
fun plain(x: Double): String = BigDecimal(x.toString()).stripTrailingZeros().toPlainString()

/** Why [coordinate] (null: its fields are empty) is not a position from [lo] to [hi] degrees, or null if it is. */
private fun coordinateError(coordinate: Coordinate?, lo: Double, hi: Double, range: String): String? {
    if (coordinate == null) return "Required"
    val value = coordinate.value ?: return coordinate.reason
    return if (value in lo..hi) null else "Must be $range"
}

/** Why [text] is not an acceptable number from [lo] to [hi], or null if it is. */
private fun numberError(text: String, lo: Double, hi: Double, range: String): String? {
    if (text.isBlank()) return "Required"
    val value = parseDecimal(text) ?: return "Not a number"
    return if (value in lo..hi) null else "Must be $range"
}
