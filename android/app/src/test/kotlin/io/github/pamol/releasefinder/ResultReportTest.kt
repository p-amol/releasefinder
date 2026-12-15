package io.github.pamol.releasefinder

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.fail

/** The Result tab's content, without a screen. */
class ResultReportTest {

    private fun located(form: SurveyForm): ResultReport =
        (form.locate() as? Outcome.Located)?.report ?: fail("not located: ${form.locate()}")

    /**
     * The example survey gives the Streamlit app's numbers, word for word
     * (taken from the Python app: show_results and results_table).
     */
    @Test
    fun exampleSurveyGivesThePythonResult() {
        val report = located(SurveyForm.example())
        assertEquals("0.003617°N", report.latitude)
        assertEquals("77.362780°E", report.longitude)
        assertEquals("0°00.2170'N", report.latitudeDm) // as the Streamlit app's caption
        assertEquals("77°21.7668'E", report.longitudeDm)
        assertEquals("Depth (given)", report.depthLabel)
        assertEquals("4744 m", report.depth)
        assertEquals("12.6 m", report.rms)
        assertNull(report.anchorDistance)
        assertEquals(
            listOf(
                ShipLine("1", "5.139", "5.149", "-9.7"),
                ShipLine("2", "5.202", "5.213", "-10.5"),
                ShipLine("3", "5.075", "5.091", "-16.4"),
            ),
            report.ships,
        )
        val texts = report.notices.map { it.text }
        assertEquals("95% error ellipse (for 5 m range errors): 63 m by 44 m, long axis towards 93°.", texts[0])
        assertTrue("typically 0.4 times the depth" in texts[1], texts[1])
        assertEquals(2, texts.size) // no geometry warnings: testdata expects none
        assertEquals(3, report.map.ships.size)
        assertEquals(3, report.map.radiiM.count { it != null })
        assertTrue(report.csv.startsWith("Latitude,Longitude,Depth (m),"))
        assertEquals(
            "Release position 0.003617°N 77.362780°E (0°00.2170'N 77°21.7668'E), " +
                "depth (given) 4744 m, RMS misfit 12.6 m.",
            report.summary,
        )
    }

    /** testdata/example_equator.json: anchor_offset_m is 358.6 for its anchor_drop. */
    @Test
    fun anchorDistance() {
        val form = SurveyForm.example().copy(anchorOn = true, anchorLat = "0.0006", anchorLon = "77.3616")
        assertEquals("359 m", located(form).anchorDistance)
    }

    /** The same anchor typed in degrees and minutes (Python: test_anchor_in_degrees_and_minutes). */
    @Test
    fun anchorInDegreesAndMinutes() {
        val form = SurveyForm.example().copy(anchorOn = true, anchorLat = "0 00.036", anchorLon = "77 21.696")
        assertEquals("359 m", located(form).anchorDistance)
    }

    @Test
    fun anIncompleteFormSaysWhatIsMissing() {
        val form = SurveyForm.example().copy(fitSoundSpeed = true, depthM = "", anchorOn = true, anchorLat = "95")
        assertEquals(
            Outcome.NotReady(
                listOf(
                    "At least 4 complete rows are needed with these options.",
                    "Release depth: Required",
                    "Anchor latitude: Must be between -90 and 90",
                    "Anchor longitude: Required",
                ),
            ),
            form.locate(),
        )
    }

    @Test
    fun fittedDepthAndLeftOutRowsAreReported() {
        val example = SurveyForm.example()
        val form = example.copy(
            // A fourth ship (the first one again) and an unusable row.
            rows = example.rows + example.rows[0] + RowText("north", "77.36", "5"),
            fitDepth = true,
        )
        val report = located(form)
        assertEquals("Depth (fitted)", report.depthLabel)
        val texts = report.notices.map { it.text }
        assertEquals("1 row is left out (see the Survey tab).", texts[0])
        assertTrue(texts[1].startsWith("Fitted depth: "), texts[1])
        assertEquals(4, report.ships.size)
    }

    /** Three ranges are enough, with a warning that nothing checks them. */
    @Test
    fun depthFittedFromTheThreeExampleRanges() {
        val report = located(SurveyForm.example().copy(fitDepth = true))
        assertTrue(report.notices.any { it.text.startsWith("Fitted depth: 4730 m") })
        assertTrue(report.notices.any { it.text.startsWith("Three ranges are just enough") })
        assertEquals(listOf("0.0", "0.0", "0.0"), report.ships.map { it.misfitM })
    }
}
