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
import java.io.File

/**
 * Ports of the table tests in python/tests/test_app.py, same names in
 * camelCase, then tests of the CSV reader itself (pandas does that part in
 * Python, so it has no Python tests).
 */
class SurveyCsvTest {

    /** A table row from cells in COLUMNS order. */
    private fun row(vararg cells: String) = COLUMNS.zip(cells).toMap()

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
                RowProblem(4, "Latitude 'north' is not a number"),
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
}
