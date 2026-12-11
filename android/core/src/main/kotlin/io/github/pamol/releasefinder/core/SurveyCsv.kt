/*
 * Reading a survey table: a port of the table code in
 * python/src/releasefinder/app.py (check_rows, describe_problems,
 * read_survey_csv, depth_from_old_column, load_example_data). See chapter 15
 * of the guide.
 *
 * Python reads CSV files with pandas. Here a small reader, parseCsv, does
 * that job, so core still needs no library. The messages are the Python
 * ones, word for word.
 */
package io.github.pamol.releasefinder.core

import java.math.BigDecimal
import java.math.RoundingMode
import kotlin.math.abs
import kotlin.math.round

// Table columns. "Distance (km)" is the measured slant range; the name is kept
// so that CSV files written for the earlier version still load.
val COLUMNS = listOf("Latitude", "Longitude", "Distance (km)")
const val OLD_DEPTH_COLUMN = "Depth (km)" // per-row depth, from the earlier version
const val EXAMPLE_DEPTH_M = 4744.0

private val LIMITS = mapOf("Latitude" to Pair(-90.0, 90.0), "Longitude" to Pair(-180.0, 180.0))
/**
 * The two ways the table shows positions. In degrees and minutes each
 * position takes three columns: whole degrees, minutes, and the hemisphere,
 * which alone gives the sign (no minus key needed, and 0 30 S is not "-0").
 * Python: DECIMAL_FORMAT, DM_FORMAT.
 */
enum class PositionFormat(val label: String) {
    DECIMAL("Decimal degrees"),
    DEGREES_MINUTES("Degrees and minutes"),
}

/** The columns of one position in degrees and minutes, and its side letters. */
data class DmPart(val degrees: String, val minutes: String, val side: String, val positive: String, val negative: String)

val DM_PARTS = mapOf(
    "Latitude" to DmPart("Lat deg", "Lat min", "N/S", "N", "S"),
    "Longitude" to DmPart("Lon deg", "Lon min", "E/W", "E", "W"),
)
val DM_COLUMNS = DM_PARTS.values.flatMap { listOf(it.degrees, it.minutes, it.side) } + COLUMNS[2]
private val SIDE_COLUMNS = DM_PARTS.values.map { it.side }

const val SHOWN_PROBLEMS = 10 // list at most this many skipped rows by name

/** One ping: where the ship was, and the slant range it measured. */
data class Station(val lat: Double, val lon: Double, val slantRangeKm: Double)

/** A row that cannot be used, and why. [index] counts the table's rows from 0. */
data class RowProblem(val index: Int, val reason: String)

/** The usable rows, each with its index in the table, and the problems of the rest. */
class CheckedRows(val kept: List<IndexedValue<Station>>, val problems: List<RowProblem>)

// A number as people write one: 4.76, -0.5, .5, 1e3. Not "NaN", "Infinity",
// hexadecimal or Java's 1d, which Kotlin's toDouble() would also accept.
private val DECIMAL = Regex("""[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?""")

/** The number in [text], or null if it is not a plain decimal number. */
fun parseDecimal(text: String): Double? = text.trim().takeIf { DECIMAL.matches(it) }?.toDouble()

// Positions are written in decimal degrees (12.576117) or in degrees and
// minutes separated by a space (12 34.567), as GPS units show them but
// without the degree sign, which a phone's number keypad lacks. A minus sign
// means south or west in both.
private val DEGREES_MINUTES = Regex("""([+-]?)(\d+)\s+(\d+\.?\d*|\.\d+)""")
private const val POSITION_HINT = "write 12.5761 or 12 34.567"

/**
 * A latitude or longitude read from text: its [value] in decimal degrees,
 * or null and the [reason] it is not a position, which completes a sentence
 * that starts with the column name.
 */
data class Coordinate(val value: Double?, val reason: String?)

/** A latitude or longitude in either format. Python: parse_coordinate(). */
fun parseCoordinate(raw: String): Coordinate {
    val text = raw.trim()
    DEGREES_MINUTES.matchEntire(text)?.let { match ->
        val (sign, degrees, minutesText) = match.destructured
        val minutes = minutesText.toDouble()
        if (minutes >= 60) {
            return Coordinate(null, "'$text' has ${general(minutes)} minutes; minutes must be below 60")
        }
        // The sign belongs to the whole value: -0 30 is half a degree south,
        // although the degrees, -0, are just 0.
        val value = degrees.toInt() + minutes / 60
        return Coordinate(if (sign == "-") -value else value, null)
    }
    parseDecimal(text)?.let { return Coordinate(it, null) }
    return Coordinate(null, "'$text' is not a position ($POSITION_HINT)")
}

private val WHOLE = Regex("""\d+""")
private val UNSIGNED = Regex("""\d+\.?\d*|\.\d+""")

/**
 * A latitude or longitude from separate degrees and minutes fields and a
 * hemisphere ([positive]: north or east). Neither field has a sign: the
 * hemisphere gives it, so 0 and 30 in the south is -0.5. Python:
 * join_degrees_minutes().
 */
fun joinDegreesMinutes(degreesText: String, minutesText: String, positive: Boolean): Coordinate {
    val degrees = degreesText.trim()
    val minutesTrimmed = minutesText.trim()
    if (!WHOLE.matches(degrees)) {
        return Coordinate(null, "degrees '$degrees' are not a whole number (write the rest as minutes)")
    }
    if (!UNSIGNED.matches(minutesTrimmed)) {
        return Coordinate(null, "minutes '$minutesTrimmed' are not a number")
    }
    val minutes = minutesTrimmed.toDouble()
    if (minutes >= 60) {
        return Coordinate(null, "has ${general(minutes)} minutes; minutes must be below 60")
    }
    val value = degrees.toInt() + minutes / 60
    return Coordinate(if (positive) value else -value, null)
}

/** [value] to at most [places] decimals, without trailing zeros: 30, 12.5. */
fun roundedText(value: Double, places: Int): String =
    // BigDecimal(x) is the double's exact value, rounded as Python's format();
    // it has no negative zero, so -0.0000001 is "0" as in Python.
    BigDecimal(value).setScale(places, RoundingMode.HALF_EVEN).stripTrailingZeros().toPlainString()

/** Degrees and minutes fields as typed, and the side ([positive]: north or east). */
data class DmText(val degrees: String = "", val minutes: String = "", val positive: Boolean = true)

/**
 * The degrees, minutes and side to show for a position written either way,
 * when the table is switched to degrees and minutes. Degrees and minutes
 * are kept as written; decimal degrees are converted, to four decimals of a
 * minute. Text that is not a position is kept in the degrees field, for the
 * user to correct. Python: degrees_minutes_texts().
 */
fun degreesMinutesTexts(raw: String): DmText {
    if (raw.isBlank()) return DmText()
    val text = raw.trim()
    DEGREES_MINUTES.matchEntire(text)?.let { match ->
        val (sign, degrees, minutes) = match.destructured
        return DmText(degrees, minutes, sign != "-")
    }
    val value = parseCoordinate(text).value ?: return DmText(text, "", true)
    val (degrees, minutes, positive) = splitDegreesMinutes(value)
    return DmText("$degrees", roundedText(minutes, 4), positive)
}

/**
 * The decimal-degrees text for degrees and minutes fields, when the table
 * is switched back: six decimals (about 0.1 m). Fields that are not a
 * position are kept as "degrees minutes" text, for the user to correct.
 * Python: decimal_text().
 */
fun decimalText(dm: DmText): String {
    val degrees = dm.degrees.trim()
    val minutes = dm.minutes.trim()
    if (degrees.isEmpty() && minutes.isEmpty()) return ""
    val value = joinDegreesMinutes(degrees, minutes, dm.positive).value
        ?: return "${if (dm.positive) "" else "-"}$degrees $minutes".trim()
    return roundedText(value, 6)
}

/**
 * DEGREES_MINUTES if every position given is written in degrees and
 * minutes, else DECIMAL (also when they are mixed, or there are none): the
 * format a table opens in, for the positions of a file. Python:
 * position_format().
 */
fun positionFormat(texts: List<String>): PositionFormat {
    val given = texts.map { it.trim() }.filter { it.isNotEmpty() }
    return if (given.isNotEmpty() && given.all { DEGREES_MINUTES.matches(it) }) {
        PositionFormat.DEGREES_MINUTES
    } else {
        PositionFormat.DECIMAL
    }
}

/**
 * A number the way Python's f"{x:g}" shows it, for the usual cases: 95, not
 * 95.0; 4.76 as it is.
 */
fun general(x: Double): String =
    if (x == round(x) && abs(x) < 1e15) x.toLong().toString() else x.toString()

/**
 * Split a table into usable rows and the reasons the other rows are not.
 *
 * Each row maps column names to the text in that cell (a missing column is
 * an empty cell). A row is usable when Latitude and Longitude are positions
 * (decimal degrees or degrees and minutes, see [parseCoordinate]) on the
 * globe and Distance (km) is a positive number. Rows that are entirely
 * empty (blank lines) are dropped without comment.
 *
 * The rows have the columns in COLUMNS, or those in DM_COLUMNS (positions
 * as degrees, minutes and side, see [joinDegreesMinutes]). Messages name
 * the position either way.
 */
fun checkRows(rows: List<Map<String, String>>): CheckedRows {
    val dm = rows.any { DM_COLUMNS[0] in it }
    val kept = mutableListOf<IndexedValue<Station>>()
    val problems = mutableListOf<RowProblem>()
    for ((index, row) in rows.withIndex()) {
        // The side columns always hold a letter, so they do not make a row filled.
        if (row.filterKeys { it !in SIDE_COLUMNS }.values.all { it.isBlank() }) continue // blank
        val reasons = mutableListOf<String>()
        val numbers = mutableMapOf<String, Double>()
        for (column in COLUMNS) {
            val value: Double
            if (column in LIMITS) {
                val coordinate: Coordinate
                if (dm) {
                    val part = DM_PARTS.getValue(column)
                    val degrees = row[part.degrees].orEmpty()
                    val minutes = row[part.minutes].orEmpty()
                    if (degrees.isBlank() && minutes.isBlank()) {
                        reasons += "$column is empty"
                        continue
                    }
                    coordinate = joinDegreesMinutes(degrees, minutes, row[part.side] != part.negative)
                } else {
                    val raw = row[column].orEmpty()
                    if (raw.isBlank()) {
                        reasons += "$column is empty"
                        continue
                    }
                    coordinate = parseCoordinate(raw)
                }
                if (coordinate.value == null) {
                    reasons += "$column ${coordinate.reason}"
                    continue
                }
                value = coordinate.value
                val (lo, hi) = LIMITS.getValue(column)
                if (value !in lo..hi) {
                    reasons += "$column ${general(value)} is outside ${general(lo)} to ${general(hi)}"
                }
            } else {
                val raw = row[column].orEmpty()
                if (raw.isBlank()) {
                    reasons += "$column is empty"
                    continue
                }
                val number = parseDecimal(raw)
                if (number == null) {
                    reasons += "$column '${raw.trim()}' is not a number"
                    continue
                }
                value = number
                if (value <= 0) reasons += "$column ${general(value)} is not positive"
            }
            numbers[column] = value
        }
        if (reasons.isNotEmpty()) {
            problems += RowProblem(index, reasons.joinToString("; "))
        } else {
            kept += IndexedValue(index, Station(numbers.getValue(COLUMNS[0]), numbers.getValue(COLUMNS[1]), numbers.getValue(COLUMNS[2])))
        }
    }
    return CheckedRows(kept, problems)
}

/**
 * The skipped rows as list lines ("- Row 3: Latitude is empty"), at most
 * [SHOWN_PROBLEMS] of them. [label] turns an index into the name the user
 * sees, e.g. "Line 5".
 */
fun describeProblems(problems: List<RowProblem>, label: (Int) -> String): String {
    var lines = problems.map { "- ${label(it.index)}: ${it.reason}" }
    if (lines.size > SHOWN_PROBLEMS) {
        val hidden = lines.size - SHOWN_PROBLEMS
        lines = lines.take(SHOWN_PROBLEMS) + "- … and $hidden more"
    }
    return lines.joinToString("\n")
}

/** One CSV record: its fields, and the line of the file it starts on (from 1). */
class CsvRecord(val fields: List<String>, val line: Int)

/**
 * Split CSV text into records (RFC 4180): fields separated by commas, a
 * field in double quotes may contain commas, line breaks and "" for a
 * quote. Handles Windows line endings and the byte-order mark that some
 * spreadsheets write at the start. A blank line is a record with one empty
 * field, so that line numbers stay right.
 */
fun parseCsv(text: String): List<CsvRecord> {
    val s = text.removePrefix("﻿")
    val records = mutableListOf<CsvRecord>()
    var fields = mutableListOf<String>()
    val field = StringBuilder()
    var line = 1 // the line being read
    var start = 1 // the line the current record started on
    var quoted = false
    var i = 0
    while (i < s.length) {
        val c = s[i]
        if (quoted) {
            if (c == '"' && s.getOrNull(i + 1) == '"') {
                field.append('"') // "" inside quotes is one quote
                i++
            } else if (c == '"') {
                quoted = false
            } else {
                if (c == '\n') line++
                field.append(c)
            }
        } else {
            when (c) {
                '"' -> quoted = true
                ',' -> {
                    fields += field.toString()
                    field.clear()
                }
                '\r' -> {} // Windows line ends are \r\n: the \n ends the record
                '\n' -> {
                    fields += field.toString()
                    field.clear()
                    records += CsvRecord(fields, start)
                    fields = mutableListOf()
                    line++
                    start = line
                }
                else -> field.append(c)
            }
        }
        i++
    }
    require(!quoted) { "the quoted field starting on line $start is never closed" }
    if (field.isNotEmpty() || fields.isNotEmpty()) { // last line without a line break
        fields += field.toString()
        records += CsvRecord(fields, start)
    }
    return records
}

/**
 * What reading a survey file gave: the usable [stations] (null if there are
 * none, or the file cannot be used), [warnings] and [errors] to show, the
 * release depth from an earlier-version file's per-row depth column, and
 * the usable rows' [texts] as written in the file (latitude, longitude,
 * range), so a position in degrees and minutes is shown as it was written.
 */
class SurveyFile(
    val stations: List<Station>?,
    val warnings: List<String> = emptyList(),
    val errors: List<String> = emptyList(),
    val oldDepthM: Double? = null,
    val texts: List<List<String>> = emptyList(),
)

/**
 * Read a survey CSV file called [name], report rows that cannot be used,
 * and return the usable rows.
 *
 * Rows are reported by their line number in the file (the header is line
 * 1), so they can be found in a text editor or spreadsheet.
 */
fun readSurveyCsv(text: String, name: String): SurveyFile {
    val records = try {
        parseCsv(text)
    } catch (e: IllegalArgumentException) {
        return SurveyFile(null, errors = listOf("Cannot read $name: ${e.message}."))
    }
    val header = records.firstOrNull()?.fields?.map { it.trim() }.orEmpty()
    val missing = COLUMNS.filter { it !in header }
    if (missing.isNotEmpty()) {
        return SurveyFile(
            null,
            errors = listOf(
                "The CSV file must contain the columns: ${COLUMNS.joinToString(", ")}. " +
                    "Missing: ${missing.joinToString(", ")}.",
            ),
        )
    }
    val data = records.drop(1)
    // pandas refuses a file with a row longer than the header; so do we.
    data.firstOrNull { it.fields.size > header.size }?.let {
        return SurveyFile(
            null,
            errors = listOf("Line ${it.line} of $name has ${it.fields.size} fields, but the header has ${header.size}."),
        )
    }
    val rows = data.map { record -> header.indices.associate { k -> header[k] to record.fields.getOrElse(k) { "" } } }
    val checked = checkRows(rows)
    val warnings = mutableListOf<String>()
    if (checked.problems.isNotEmpty()) {
        val total = checked.kept.size + checked.problems.size
        warnings += "${checked.problems.size} of $total rows in $name were skipped:\n\n" +
            describeProblems(checked.problems) { "Line ${data[it].line}" }
    }
    if (checked.kept.isEmpty()) {
        return SurveyFile(null, warnings, listOf("No usable rows in $name."))
    }
    val oldDepthM = depthFromOldColumn(checked.kept.map { rows[it.index] })
    val texts = checked.kept.map { kept -> COLUMNS.map { rows[kept.index].getValue(it).trim() } }
    return SurveyFile(checked.kept.map { it.value }, warnings, oldDepthM = oldDepthM, texts = texts)
}

/**
 * The release depth (m) from an earlier-version table's per-row depth
 * column (its median), or null if there is no such column.
 */
fun depthFromOldColumn(rows: List<Map<String, String>>): Double? {
    if (rows.none { OLD_DEPTH_COLUMN in it }) return null
    val depths = rows.mapNotNull { row -> row[OLD_DEPTH_COLUMN]?.let(::parseDecimal) }.filter { it > 0 }.sorted()
    if (depths.isEmpty()) return null
    val middle = depths.size / 2
    val median = if (depths.size % 2 == 1) depths[middle] else (depths[middle - 1] + depths[middle]) / 2
    return median * 1000
}

/** The three-range example survey (testdata/example_equator.json). */
fun loadExampleData(): List<Station> = listOf(
    Station(-0.008671, 77.375983, 5.139),
    Station(-0.011590, 77.350592, 5.202),
    Station(0.020340, 77.362718, 5.075),
)
