package io.github.pamol.releasefinder.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import java.io.File

/** The CSV export, compared with what the Streamlit app writes. */
class ExportTest {

    /**
     * The Python app's export for the example survey (export_table(...)
     * .to_csv(index=False)), copied from a run. Kotlin must write the same
     * header and the same values; numbers may differ in the last digits,
     * like the fixes themselves (chapter 14).
     */
    private val pythonExport = """
        Latitude,Longitude,Depth (m),Depth fitted,Sound-speed factor,RMS misfit (m),Range error assumed (m),95% ellipse semi-major (m),95% ellipse semi-minor (m),95% ellipse azimuth (deg),Warnings
        0.00361726575254576,77.36278019373296,4743.9999074451625,False,1.0,12.557124475474296,5.0,31.725574980502213,22.123256195348365,92.97222820923447,

    """.trimIndent()

    @Test
    fun exampleSurveyExportsAsThePythonAppDoes() {
        val example = loadExampleData()
        val fix = locate(example.map { it.lat }, example.map { it.lon }, example.map { it.slantRangeKm * 1000 }, EXAMPLE_DEPTH_M)
        val kotlin = exportCsv(fix, 5.0).lines()
        val python = pythonExport.lines()
        assertEquals(python[0], kotlin[0]) // the header, exactly
        val k = kotlin[1].split(",")
        val p = python[1].split(",")
        assertEquals(p.size, k.size)
        for (i in p.indices) {
            val pv = p[i].toDoubleOrNull()
            if (pv == null) assertEquals(p[i], k[i], EXPORT_COLUMNS[i]) else assertEquals(pv, k[i].toDouble(), 1e-6, EXPORT_COLUMNS[i])
        }
        assertEquals("", kotlin[2]) // ends with a line break
    }

    /** Kotlin's toString() would write 3.0E-4; spreadsheets and people prefer 0.0003. */
    @Test
    fun smallNumbersAreWrittenWithoutAnExponent() {
        val s = exactRing(List(4) { 1.0 }, lat = 0.0003, lon = -0.0002)
        val fix = locate(s.lats, s.lons, s.rangesM, 4744.0)
        val values = exportCsv(fix, 5.0).lines()[1]
        assertFalse('E' in values, values)
        assertTrue(values.startsWith("0.0003"), values)
    }

    /** The warnings column holds the codes, as the shared case expects. */
    @Test
    fun warningsAreListedByCode() {
        val dir = File(System.getProperty("testdata.dir") ?: error("testdata.dir is not set"))
        val case = Json.parseToJsonElement(File(dir, "synthetic_straight_track.json").readText()).jsonObject
        val stations = case.getValue("stations").jsonArray.map { it.jsonObject }
        val fix = locate(
            stations.map { it.getValue("lat").jsonPrimitive.double },
            stations.map { it.getValue("lon").jsonPrimitive.double },
            stations.map { it.getValue("slant_range_km").jsonPrimitive.double * 1000 },
            case.getValue("depth_km").jsonPrimitive.double * 1000,
            fitDepth = case["options"]?.jsonObject?.get("fit_depth")?.jsonPrimitive?.boolean ?: false,
        )
        val warnings = exportCsv(fix, 5.0).lines()[1].split(",").last()
        val expected = case.getValue("expected").jsonObject.getValue("warnings").jsonArray.map { it.jsonPrimitive.content }
        assertEquals(expected.sorted(), warnings.split("; ").sorted())
    }
}
