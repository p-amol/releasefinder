package io.github.pamol.releasefinder.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.CsvSource
import java.io.File
import java.util.Locale
import java.util.SplittableRandom
import kotlin.math.abs

/**
 * Ports of the table tests in python/tests/test_app.py, same names in
 * camelCase, then tests of the CSV reader itself (pandas does that part in
 * Python, so it has no Python tests).
 */
class SurveyCsvTest {

    /** A table row from cells in COLUMNS order. */
    private fun row(vararg cells: String) = COLUMNS.zip(cells).toMap()

    /** A number as Python's repr() shows it in a text cell: 12.576117, not 1.2E1. */
    private fun plainNumber(x: Double) = java.math.BigDecimal(x.toString()).stripTrailingZeros().toPlainString()

    @Test
    fun depthFromAnEarlierVersionCsv() {
        val old = listOf("4.7", "4.8", "", "0.0").map { mapOf(OLD_DEPTH_COLUMN to it) }
        assertEquals(4750.0, depthFromOldColumn(old)!!, 1e-9)
        assertNull(depthFromOldColumn(listOf(mapOf("Latitude" to "0.0"))))
    }

    // A CSV file with one usable row and one of each kind of problem. The
    // header is line 1; line 4 is blank and should be passed over without
    // comment.
    private val messyCsv = """
        Latitude,Longitude,Distance (km)
        0.01,77.36,4.76
        95,77.36,4.76

        0.01,,4.76
        north,77.36,4.76
        0.01,200,-1

    """.trimIndent()

    @Test
    fun checkRowsGivesAReasonForEachSkippedRow() {
        val records = parseCsv(messyCsv)
        val header = records[0].fields
        val rows = records.drop(1).map { r -> header.zip(r.fields).toMap() }
        val checked = checkRows(rows)

        assertEquals(listOf(0), checked.kept.map { it.index })
        assertEquals(Station(0.01, 77.36, 4.76), checked.kept[0].value) // text becomes numbers
        assertEquals(
            listOf(
                RowProblem(1, "Latitude 95 is outside -90 to 90"),
                RowProblem(3, "Longitude is empty"),
                RowProblem(4, "Latitude 'north' is not a position (write 12.5761 or 12 34.567)"),
                RowProblem(5, "Longitude 200 is outside -180 to 180; Distance (km) -1 is not positive"),
            ),
            checked.problems,
        )
    }

    @Test
    fun longProblemListsAreCutShort() {
        val problems = List(SHOWN_PROBLEMS + 3) { RowProblem(it, "Latitude is empty") }
        val lines = describeProblems(problems) { "Row ${it + 1}" }.lines()

        assertEquals("- Row 1: Latitude is empty", lines[0])
        assertEquals(SHOWN_PROBLEMS + 1, lines.size)
        assertEquals("- … and 3 more", lines.last())
    }

    @Test
    fun skippedCsvRowsAreReportedByLineNumber() {
        val read = readSurveyCsv(messyCsv, "survey.csv")

        assertEquals(1, read.stations!!.size)
        assertEquals(emptyList<String>(), read.errors)
        val warning = read.warnings.single()
        assertTrue(warning.startsWith("4 of 5 rows in survey.csv were skipped"), warning)
        for (line in listOf(3, 5, 6, 7)) { // the file's own line numbers
            assertTrue("- Line $line:" in warning, warning)
        }
    }

    @Test
    fun aCsvWithoutUsableRowsIsAnError() {
        val read = readSurveyCsv("Latitude,Longitude,Distance (km)\n95,0,1\n", "survey.csv")
        assertNull(read.stations)
        assertEquals(listOf("No usable rows in survey.csv."), read.errors)
    }

    @Test
    fun aCsvMissingAColumnNamesIt() {
        val read = readSurveyCsv("Latitude,Longitude\n0,0\n", "survey.csv")
        assertNull(read.stations)
        assertTrue("Missing: Distance (km)." in read.errors[0], read.errors[0])
    }

    // --- Kotlin only: the CSV reader ---------------------------------------------

    @Test
    fun quotedFieldsKeepCommasQuotesAndLineBreaks() {
        val records = parseCsv("a,\"b, c\",\"say \"\"hi\"\"\"\n\"two\nlines\",x\nlast,row")
        assertEquals(listOf("a", "b, c", "say \"hi\""), records[0].fields)
        assertEquals(listOf("two\nlines", "x"), records[1].fields)
        assertEquals(2, records[1].line)
        assertEquals(4, records[2].line) // the quoted line break counts
        assertEquals(listOf("last", "row"), records[2].fields) // no final line break
    }

    /** What a spreadsheet on Windows writes: a byte-order mark and \r\n. */
    @Test
    fun windowsSpreadsheetFile() {
        val read = readSurveyCsv("﻿Latitude,Longitude,Distance (km)\r\n0.01,77.36,4.76\r\n", "excel.csv")
        assertEquals(listOf(Station(0.01, 77.36, 4.76)), read.stations)
    }

    @Test
    fun extraColumnsAndSpacesAreFine() {
        val read = readSurveyCsv("Time, Latitude , Longitude,Distance (km)\n12:00, 0.01 ,77.36,4.76\n", "s.csv")
        assertEquals(listOf(Station(0.01, 77.36, 4.76)), read.stations)
    }

    @Test
    fun anUnclosedQuoteIsAnError() {
        val read = readSurveyCsv("Latitude,Longitude,Distance (km)\n\"0.01,77.36,4.76\n", "s.csv")
        assertNull(read.stations)
        assertEquals(listOf("Cannot read s.csv: the quoted field starting on line 2 is never closed."), read.errors)
    }

    @Test
    fun aRowLongerThanTheHeaderIsAnError() {
        val read = readSurveyCsv("Latitude,Longitude,Distance (km)\n0.01,77.36,4.76,9\n", "s.csv")
        assertNull(read.stations)
        assertEquals(listOf("Line 2 of s.csv has 4 fields, but the header has 3."), read.errors)
    }

    /** Only plain decimals count as numbers: no NaN, infinity or hexadecimal. */
    @Test
    fun numbersMustBePlainDecimals() {
        for (text in listOf("4.76", "-0.5", "+.5", "5.", "1e3", "2.5E-1", " 7 ")) {
            assertTrue(parseDecimal(text) != null, text)
        }
        for (text in listOf("inf", "Infinity", "NaN", "0x10", "1d", "1,5", "", "-")) {
            assertNull(parseDecimal(text), text)
        }
        val problems = checkRows(listOf(row("0", "0", "inf"))).problems
        assertEquals(listOf(RowProblem(0, "Distance (km) 'inf' is not a number")), problems)
    }

    @Test
    fun exampleDataIsTheSharedExampleSurvey() {
        val dir = File(System.getProperty("testdata.dir") ?: error("testdata.dir is not set"))
        val case = Json.parseToJsonElement(File(dir, "example_equator.json").readText()).jsonObject
        val stations = case.getValue("stations").jsonArray.map { it.jsonObject }.map {
            Station(
                it.getValue("lat").jsonPrimitive.double,
                it.getValue("lon").jsonPrimitive.double,
                it.getValue("slant_range_km").jsonPrimitive.double,
            )
        }
        assertEquals(stations, loadExampleData())
        assertEquals(case.getValue("depth_km").jsonPrimitive.double * 1000, EXAMPLE_DEPTH_M, 1e-9)
    }

    // --- Positions in degrees and minutes (Python: test_app.py) ---------------

    @ParameterizedTest(name = "\"{0}\"")
    @CsvSource(
        delimiter = '|',
        value = [
            "12.576117 | 12.576117", // decimal degrees
            "12 34.567 | 12.5761166666666667", // degrees and minutes
            "-12 34.567 | -12.5761166666666667", // minus: south or west
            "-0 30 | -0.5", // the sign of -0 degrees is not lost
            "'  7   05.5 ' | 7.0916666666666667", // any spaces
            "+3 0 | 3.0",
            "12 .5 | 12.0083333333333333",
        ],
    )
    fun parseCoordinateReadsBothFormats(text: String, expected: Double) {
        val coordinate = parseCoordinate(text)
        assertNull(coordinate.reason)
        assertEquals(expected, coordinate.value!!, 1e-12)
    }

    @ParameterizedTest(name = "\"{0}\"")
    @CsvSource(
        delimiter = '|',
        quoteCharacter = '"', // the texts and reasons contain apostrophes
        value = [
            "12 75 | '12 75' has 75 minutes; minutes must be below 60",
            "12 60 | '12 60' has 60 minutes; minutes must be below 60",
            "12.5 30 | '12.5 30' is not a position", // degrees must be whole
            "12°34.567'N | is not a position", // no symbols (phone keypads)
            "12 34 56 | is not a position", // no seconds
            "12 -3 | is not a position",
            "north | is not a position (write 12.5761 or 12 34.567)",
        ],
    )
    fun parseCoordinateExplainsWhatItCannotRead(text: String, reason: String) {
        val coordinate = parseCoordinate(text)
        assertNull(coordinate.value)
        assertTrue(reason in coordinate.reason!!, coordinate.reason)
    }

    /** Python: test_join_degrees_minutes. */
    @ParameterizedTest(name = "\"{0}\" \"{1}\" {2}")
    @CsvSource(
        delimiter = '|',
        ignoreLeadingAndTrailingWhitespace = false,
        value = [
            "12|34.567|true|12.576116666666667",
            "0|30|false|-0.5", // the equator case: no -0 needed
            " 7 | 05.5 |true|7.0916666666666667",
            "12|.5|false|-12.008333333333333",
            "180|0|false|-180.0",
        ],
    )
    fun joinDegreesMinutes(degrees: String, minutes: String, positive: Boolean, expected: Double) {
        val coordinate = joinDegreesMinutes(degrees, minutes, positive)
        assertNull(coordinate.reason)
        assertEquals(expected, coordinate.value!!, 1e-12)
    }

    /** Python: test_join_degrees_minutes_explains_what_it_cannot_read. */
    @ParameterizedTest(name = "\"{0}\" \"{1}\"")
    @CsvSource(
        delimiter = '|',
        quoteCharacter = '"', // the reasons contain apostrophes
        emptyValue = "",
        value = [
            "12.5 | 30 | degrees '12.5' are not a whole number",
            "-12 | 30 | degrees '-12' are not a whole number", // the toggle signs
            "\"\" | 30 | degrees '' are not a whole number",
            "12 | -3 | minutes '-3' are not a number",
            "12 | \"\" | minutes '' are not a number",
            "12 | 60 | has 60 minutes; minutes must be below 60",
        ],
    )
    fun joinDegreesMinutesExplainsWhatItCannotRead(degrees: String, minutes: String, reason: String) {
        val coordinate = joinDegreesMinutes(degrees, minutes, true)
        assertNull(coordinate.value)
        assertTrue(reason in coordinate.reason!!, coordinate.reason)
    }

    /**
     * Decimal → degrees and minutes → decimal, as when the switch is flipped.
     * Python: test_switching_format_keeps_positions_to_a_tenth_of_a_metre.
     */
    @Test
    fun switchingFormatKeepsPositionsToATenthOfAMetre() {
        val rng = SplittableRandom(1)
        repeat(10_000) {
            val value = rng.nextDouble(-180.0, 180.0)
            val (degrees, minutes, positive) = splitDegreesMinutes(value)
            val back = joinDegreesMinutes("$degrees", String.format(Locale.ROOT, "%.4f", minutes), positive)
            assertNull(back.reason)
            // Half of 0.0001 minute is 1/1 200 000 of a degree: under 0.1 m.
            assertTrue(abs(back.value!! - value) <= 0.5e-4 / 60 + 1e-12, "$value came back as ${back.value}")
        }
    }

    /** Python: test_degrees_minutes_texts. */
    @Test
    fun degreesMinutesTexts() {
        assertEquals(DmText("12", "34.567", true), degreesMinutesTexts("12 34.567")) // as written
        assertEquals(DmText("0", "30", false), degreesMinutesTexts("-0 30"))
        assertEquals(DmText("0", "30", false), degreesMinutesTexts("-0.5")) // converted
        assertEquals(DmText("12", "34.567", true), degreesMinutesTexts(plainNumber(12 + 34.567 / 60)))
        assertEquals(DmText("11", "0", true), degreesMinutesTexts("10.9999999"))
        assertEquals(DmText(), degreesMinutesTexts(""))
        assertEquals(DmText(), degreesMinutesTexts("  "))
        assertEquals(DmText("north", "", true), degreesMinutesTexts("north")) // kept to correct
        assertEquals(DmText("12", "75", true), degreesMinutesTexts("12 75")) // kept, still reported
    }

    /** Python: test_decimal_text. */
    @Test
    fun decimalText() {
        assertEquals("12.576117", decimalText(DmText("12", "34.567", true))) // six decimals
        assertEquals("-0.5", decimalText(DmText("0", "30", false)))
        assertEquals("-180", decimalText(DmText("180", "0", false)))
        assertEquals("0", decimalText(DmText("0", "0.00001", false))) // rounds to zero: no "-0"
        assertEquals("", decimalText(DmText("", "", false)))
        assertEquals("12.5 30", decimalText(DmText("12.5", "30", true))) // kept to correct
        assertEquals("-12", decimalText(DmText("12", "", false)))
    }

    /** Python: test_switching_back_and_forth_settles_at_once. */
    @Test
    fun switchingBackAndForthSettlesAtOnce() {
        val rng = SplittableRandom(2)
        repeat(10_000) {
            val text = String.format(Locale.ROOT, "%.6f", rng.nextDouble(-180.0, 180.0))
            val once = decimalText(degreesMinutesTexts(text))
            // The last digit may move by one (0.1 m), as minutes have 4 decimals.
            assertTrue(abs(once.toDouble() - text.toDouble()) <= 1e-6 + 1e-12, "$text became $once")
            assertEquals(once, decimalText(degreesMinutesTexts(once)))
        }
    }

    /** Python: test_position_format. */
    @Test
    fun positionFormat() {
        assertEquals(PositionFormat.DEGREES_MINUTES, positionFormat(listOf("12 34.567", "-0 30", "")))
        assertEquals(PositionFormat.DECIMAL, positionFormat(listOf("12 34.567", "12.5"))) // mixed
        assertEquals(PositionFormat.DECIMAL, positionFormat(listOf("12.5", "-77.25")))
        assertEquals(PositionFormat.DECIMAL, positionFormat(listOf("", " "))) // nothing to go by
    }

    /** Python: test_check_rows_gives_the_same_stations_in_both_layouts. */
    @Test
    fun checkRowsGivesTheSameStationsInBothLayouts() {
        val decimal = loadExampleData().map { row(plainNumber(it.lat), plainNumber(it.lon), plainNumber(it.slantRangeKm)) }
        val dm = decimal.map { cells ->
            val (latDeg, latMin, north) = degreesMinutesTexts(cells.getValue("Latitude"))
            val (lonDeg, lonMin, east) = degreesMinutesTexts(cells.getValue("Longitude"))
            DM_COLUMNS.zip(
                listOf(
                    latDeg, latMin, if (north) "N" else "S",
                    lonDeg, lonMin, if (east) "E" else "W",
                    cells.getValue("Distance (km)"),
                ),
            ).toMap()
        }
        assertEquals(listOf("0", "0.5203", "S", "77", "22.559", "E", "5.139"), DM_COLUMNS.map { dm[0].getValue(it) })
        val keptDecimal = checkRows(decimal).kept.map { it.value }
        val checkedDm = checkRows(dm)
        assertEquals(emptyList<RowProblem>(), checkedDm.problems)
        for ((a, b) in keptDecimal.zip(checkedDm.kept.map { it.value })) {
            assertEquals(a.lat, b.lat, 1e-6)
            assertEquals(a.lon, b.lon, 1e-6)
            assertEquals(a.slantRangeKm, b.slantRangeKm)
        }
        // And back: within the last digit (0.52026' was shown as 0.5203').
        assertEquals("-0.008672", decimalText(degreesMinutesTexts("-0.008671")))
    }

    /** Python: test_check_rows_explains_degrees_and_minutes_rows. */
    @Test
    fun checkRowsExplainsDegreesAndMinutesRows() {
        fun dmRow(vararg cells: String) = DM_COLUMNS.zip(cells).toMap()
        val checked = checkRows(
            listOf(
                dmRow("0", "30", "S", "77", "22.559", "E", "5"),
                dmRow("12.5", "0", "N", "77", "60", "E", "5"),
                dmRow("", "", "N", "", "", "E", ""), // a side alone is a blank row
                dmRow("", "", "S", "", "", "W", "5"),
                dmRow("95", "0", "N", "77", "0", "E", "5"),
            ),
        )
        assertEquals(listOf(-0.5), checked.kept.map { it.value.lat })
        assertEquals(
            listOf(
                RowProblem(
                    1,
                    "Latitude degrees '12.5' are not a whole number (write the rest as " +
                        "minutes); Longitude has 60 minutes; minutes must be below 60",
                ),
                RowProblem(3, "Latitude is empty; Longitude is empty"),
                RowProblem(4, "Latitude 95 is outside -90 to 90"),
            ),
            checked.problems,
        )
    }

    @Test
    fun checkRowsReadsDegreesAndMinutes() {
        val checked = checkRows(
            listOf(
                row("-0 00.52026", "77 22.55898", "5.139"),
                row("0.01", "77 21.6", "5.0"),
                row("45 61", "77 21.6", "5.0"),
            ),
        )
        assertEquals(-0.008671, checked.kept[0].value.lat, 1e-12)
        assertEquals(77.375983, checked.kept[0].value.lon, 1e-12)
        assertEquals(77.36, checked.kept[1].value.lon, 1e-12)
        assertEquals(listOf(RowProblem(2, "Latitude '45 61' has 61 minutes; minutes must be below 60")), checked.problems)
    }

    /** The headers of docs/cruise-log/: ranges before the release open, later ones must not. */
    @Test
    fun cruiseLogOpensOnlyBeforeTheRelease() {
        val before = readSurveyCsv(
            "Time (UTC),Latitude,Longitude,Distance (km),Notes\n" +
                "2026-12-15 06:10:05,-0 00.5203,77.375983,5.139,first range\n",
            "before.csv",
        )
        assertEquals(1, before.stations?.size)
        assertEquals(emptyList<String>(), before.warnings + before.errors)

        val after = readSurveyCsv(
            "Time (UTC),Event,Latitude,Longitude,Slant range (km),Buoy bearing (deg true),Buoy distance (m),Notes\n" +
                "2026-12-15 07:10:05,range,-0.008671,77.375983,5.139,,,\n",
            "after.csv",
        )
        assertEquals(null, after.stations)
        assertTrue("Missing: Distance (km)" in after.errors[0])
    }

    /**
     * testdata/example_equator_degmin.csv is example_equator.json written in
     * degrees and minutes: the file keeps its text, and the fix is the
     * example's. Python: test_a_degree_minute_csv_keeps_its_text and
     * test_degree_minute_csv_gives_the_example_fix.
     */
    @Test
    fun aDegreeMinuteCsvKeepsItsTextAndGivesTheExampleFix() {
        val dir = File(System.getProperty("testdata.dir") ?: error("testdata.dir is not set"))
        val read = readSurveyCsv(File(dir, "example_equator_degmin.csv").readText(), "degmin.csv")
        assertEquals(emptyList<String>(), read.warnings + read.errors)
        assertEquals(listOf("-0 00.52026", "-0 00.69540", "0 01.22040"), read.texts.map { it[0] })

        val case = Json.parseToJsonElement(File(dir, "example_equator.json").readText()).jsonObject
        val stations = read.stations!!
        val fix = locate(
            stations.map { it.lat }, stations.map { it.lon }, stations.map { it.slantRangeKm * 1000 },
            case.getValue("depth_km").jsonPrimitive.double * 1000,
        )
        val expected = case.getValue("expected").jsonObject
        val (east, north) = LocalFrame(fix.lat, fix.lon)
            .toLocal(expected.getValue("lat").jsonPrimitive.double, expected.getValue("lon").jsonPrimitive.double)
        assertTrue(kotlin.math.hypot(east, north) < expected.getValue("tolerance_m").jsonPrimitive.double)
    }
}
