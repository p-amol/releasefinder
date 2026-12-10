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

import kotlin.math.abs
import kotlin.math.round

// Table columns. "Distance (km)" is the measured slant range; the name is kept
// so that CSV files written for the earlier version still load.
val COLUMNS = listOf("Latitude", "Longitude", "Distance (km)")
const val OLD_DEPTH_COLUMN = "Depth (km)" // per-row depth, from the earlier version
const val EXAMPLE_DEPTH_M = 4744.0

private val LIMITS = mapOf("Latitude" to Pair(-90.0, 90.0), "Longitude" to Pair(-180.0, 180.0))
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
internal fun parseDecimal(text: String): Double? = text.trim().takeIf { DECIMAL.matches(it) }?.toDouble()

/**
 * A number the way Python's f"{x:g}" shows it, for the usual cases: 95, not
 * 95.0; 4.76 as it is.
 */
internal fun general(x: Double): String =
    if (x == round(x) && abs(x) < 1e15) x.toLong().toString() else x.toString()

/**
 * Split a table into usable rows and the reasons the other rows are not.
 *
 * Each row maps column names to the text in that cell (a missing column is
 * an empty cell). A row is usable when Latitude, Longitude and
 * Distance (km) are all numbers, the position is on the globe and the range
 * is positive. Rows that are entirely empty (blank lines) are dropped
 * without comment.
 */
fun checkRows(rows: List<Map<String, String>>): CheckedRows {
    val kept = mutableListOf<IndexedValue<Station>>()
    val problems = mutableListOf<RowProblem>()
    for ((index, row) in rows.withIndex()) {
        if (row.values.all { it.isBlank() }) continue // blank
        val reasons = mutableListOf<String>()
        val numbers = mutableMapOf<String, Double>()
        for (column in COLUMNS) {
            val raw = row[column].orEmpty()
            val value = parseDecimal(raw)
            if (raw.isBlank()) {
                reasons += "$column is empty"
            } else if (value == null) {
                reasons += "$column '${raw.trim()}' is not a number"
            } else if (column in LIMITS) {
                val (lo, hi) = LIMITS.getValue(column)
                if (value !in lo..hi) {
                    reasons += "$column ${general(value)} is outside ${general(lo)} to ${general(hi)}"
                }
            } else if (value <= 0) {
                reasons += "$column ${general(value)} is not positive"
            }
            if (value != null) numbers[column] = value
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
 * none, or the file cannot be used), [warnings] and [errors] to show, and
 * the release depth from an earlier-version file's per-row depth column.
 */
class SurveyFile(
    val stations: List<Station>?,
    val warnings: List<String> = emptyList(),
    val errors: List<String> = emptyList(),
    val oldDepthM: Double? = null,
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
    return SurveyFile(checked.kept.map { it.value }, warnings, oldDepthM = oldDepthM)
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
