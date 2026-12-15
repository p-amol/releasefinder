package io.github.pamol.releasefinder

import io.github.pamol.releasefinder.core.DmText
import io.github.pamol.releasefinder.core.PositionFormat
import io.github.pamol.releasefinder.core.Station
import io.github.pamol.releasefinder.core.readSurveyCsv
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

/** The Survey tab's rules, without a screen: plain JVM tests. */
class SurveyFormTest {

    @Test
    fun exampleIsTheSharedExampleSurvey() {
        val form = SurveyForm.example()
        assertEquals(listOf("-0.008671", "77.375983", "5.139"), form.rows[0].let { listOf(it.lat, it.lon, it.rangeKm) })
        assertEquals("4744", form.depthM)
        assertEquals(3, form.stations().size)
        assertNull(form.rowProblems())
        assertNull(form.rowCountWarning())
    }

    @Test
    fun editingRows() {
        val form = SurveyForm.empty()
            .withRow(0, RowText("0.01", "77.36", "4.76"))
            .withNewRow()
            .withoutRow(1)
        assertEquals(3, form.rows.size)
        assertEquals(RowText("0.01", "77.36", "4.76"), form.rows[0])
        assertEquals(listOf(Station(0.01, 77.36, 4.76)), form.stations())
    }

    /** Empty rows are passed over; others are named with the Python messages. */
    @Test
    fun rowProblemsNameTheRow() {
        val form = SurveyForm.empty()
            .withRow(0, RowText("0.01", "77.36", "4.76"))
            .withRow(2, RowText("95", "77.36", ""))
        assertEquals(
            "These rows are left out:\n\n- Row 3: Latitude 95 is outside -90 to 90; Distance (km) is empty",
            form.rowProblems(),
        )
    }

    @Test
    fun neededRowsGrowWithTheUnknowns() {
        val form = SurveyForm.example()
        assertEquals(3, form.neededRows)
        assertEquals(3, form.copy(fitDepth = true).neededRows)
        assertEquals(4, form.copy(fitSoundSpeed = true).neededRows)
        assertEquals(5, form.copy(fitDepth = true, fitSoundSpeed = true).neededRows)
        assertEquals(
            "At least 4 complete rows are needed with these options.",
            form.copy(fitSoundSpeed = true).rowCountWarning(),
        )
    }

    @Test
    fun fieldErrors() {
        val form = SurveyForm.example()
        assertNull(form.depthError())
        assertEquals("Required", form.copy(depthM = " ").depthError())
        assertEquals("Not a number", form.copy(depthM = "deep").depthError())
        assertEquals("Must be at least 1 m", form.copy(depthM = "0").depthError())
        assertEquals("Must be at least 0.1 m", form.copy(rangeSigmaM = "0.05").rangeSigmaError())
        // The anchor is only checked when it is switched on.
        assertNull(form.copy(anchorLat = "95").anchorLatError())
        assertEquals("Must be between -90 and 90", form.copy(anchorOn = true, anchorLat = "95").anchorLatError())
        assertEquals("Must be between -180 and 180", form.copy(anchorOn = true, anchorLon = "181").anchorLonError())
    }

    @Test
    fun openingAFileReplacesTheRowsAndShowsItsMessages() {
        val csv = "Latitude,Longitude,Distance (km),Depth (km)\n0.01,77.36,4.76,4.75\nnorth,0,1,4.75\n"
        val form = SurveyForm.example().withFile(readSurveyCsv(csv, "s.csv"))
        assertEquals(listOf(RowText("0.01", "77.36", "4.76")), form.rows)
        assertEquals("4750", form.depthM)
        assertEquals(listOf(Notice.Kind.WARNING, Notice.Kind.INFO), form.notices.map { it.kind })
        assertTrue(form.notices[0].text.startsWith("1 of 2 rows in s.csv were skipped"))
        assertEquals("Release depth set to 4750 m from the file's 'Depth (km)' column.", form.notices[1].text)
    }

    /** A file in degrees and minutes opens in that format, with its digits as written. */
    @Test
    fun aDegreeMinuteFileKeepsItsText() {
        val csv = "Latitude,Longitude,Distance (km)\n-0 00.52026, 77 22.55898 ,5.139\n"
        val form = SurveyForm.example().withFile(readSurveyCsv(csv, "s.csv"))
        assertEquals(PositionFormat.DEGREES_MINUTES, form.format)
        assertEquals(DmText("0", "00.52026", false), form.rows.single().latDm)
        assertEquals(DmText("77", "22.55898", true), form.rows.single().lonDm)
        assertEquals(-0.008671, form.stations().single().lat, 1e-12)
    }

    @Test
    fun aMixedFileOpensInDecimalDegrees() {
        val csv = "Latitude,Longitude,Distance (km)\n-0 00.52026,77.375983,5.139\n"
        val form = SurveyForm.example().withFormat(PositionFormat.DEGREES_MINUTES).withFile(readSurveyCsv(csv, "s.csv"))
        assertEquals(PositionFormat.DECIMAL, form.format)
        assertEquals(RowText("-0 00.52026", "77.375983", "5.139"), form.rows.single().copy(latDm = DmText(), lonDm = DmText()))
    }

    @Test
    fun switchingFormatConvertsRowsAndAnchor() {
        val decimal = SurveyForm.example().copy(anchorOn = true, anchorLat = "-0.5", anchorLon = "")
        val dm = decimal.withFormat(PositionFormat.DEGREES_MINUTES)
        assertEquals(DmText("0", "0.5203", false), dm.rows[0].latDm)
        assertEquals(DmText("77", "22.559", true), dm.rows[0].lonDm)
        assertEquals(DmText("0", "30", false), dm.anchorLatDm)
        assertEquals(DmText(), dm.anchorLonDm)
        assertEquals(decimal.stations().size, dm.stations().size)
        decimal.stations().zip(dm.stations()).forEach { (a, b) -> assertEquals(a.lat, b.lat, 1e-6) }
        val back = dm.withFormat(PositionFormat.DECIMAL)
        assertEquals("-0.008672", back.rows[0].lat) // 0.52026' was 0.5203': 0.1 m
        assertEquals("-0.5", back.anchorLat)
        assertEquals(back, back.withFormat(PositionFormat.DECIMAL)) // same format: no change
    }

    @Test
    fun degreeMinuteRowsAreCheckedWithTheirOwnMessages() {
        val form = SurveyForm.empty().withFormat(PositionFormat.DEGREES_MINUTES)
            .withRow(0, RowText(rangeKm = "5", latDm = DmText("12.5", "0"), lonDm = DmText("77", "60")))
        assertEquals(
            "These rows are left out:\n\n- Row 1: Latitude degrees '12.5' are not a whole number (write " +
                "the rest as minutes); Longitude has 60 minutes; minutes must be below 60",
            form.rowProblems(),
        )
        // Rows with only their hemisphere set are blank, not left out.
        assertEquals(1, form.leftOutCount())
    }

    @Test
    fun aNewRowTakesTheHemispheresOfTheLast() {
        val form = SurveyForm.empty().withFormat(PositionFormat.DEGREES_MINUTES)
            .withRow(2, RowText(latDm = DmText(positive = false), lonDm = DmText(positive = false)))
            .withNewRow()
        assertEquals(RowText(latDm = DmText(positive = false), lonDm = DmText(positive = false)), form.rows.last())
        assertEquals(listOf(RowText()), SurveyForm.empty().copy(rows = emptyList()).withNewRow().rows)
    }

    /** Example and Clear keep the format: the example is converted, not left blank. */
    @Test
    fun exampleAndClearKeepTheFormat() {
        val dm = SurveyForm.empty().copy(depthM = "100").withFormat(PositionFormat.DEGREES_MINUTES)
        val example = dm.withExample()
        assertEquals(PositionFormat.DEGREES_MINUTES, example.format)
        assertEquals(DmText("0", "0.5203", false), example.rows[0].latDm)
        assertEquals("4744", example.depthM)
        assertEquals(3, example.stations().size)
        val cleared = example.cleared()
        assertEquals(PositionFormat.DEGREES_MINUTES, cleared.format)
        assertEquals(SurveyForm.empty().rows, cleared.rows)
        assertEquals("4744", cleared.depthM)
    }

    @Test
    fun anchorInDegreesAndMinutes() {
        val form = SurveyForm.example().withFormat(PositionFormat.DEGREES_MINUTES)
            .copy(anchorOn = true, anchorLatDm = DmText("0", "30", false), anchorLonDm = DmText("77", "30", true))
        assertEquals(Pair(-0.5, 77.5), form.anchor())
        assertEquals("Required", form.copy(anchorLatDm = DmText(positive = false)).anchorLatError())
        assertEquals("Must be between -90 and 90", form.copy(anchorLatDm = DmText("95", "0")).anchorLatError())
        assertEquals("minutes '' are not a number", form.copy(anchorLonDm = DmText("77", "")).anchorLonError())
    }

    @Test
    fun anchorFieldsTakeBothFormats() {
        val form = SurveyForm.example().copy(anchorOn = true, anchorLat = "-0 30", anchorLon = "77.5")
        assertNull(form.anchorLatError())
        assertEquals(Pair(-0.5, 77.5), form.anchor())
        assertEquals(
            "'12 75' has 75 minutes; minutes must be below 60",
            form.copy(anchorLat = "12 75").anchorLatError(),
        )
        assertNull(form.copy(anchorOn = false).anchor())
    }

    @Test
    fun anUnusableFileKeepsTheRows() {
        val before = SurveyForm.example()
        val form = before.withFile(readSurveyCsv("Latitude,Longitude\n0,0\n", "s.csv"))
        assertEquals(before.rows, form.rows)
        assertEquals(Notice.Kind.ERROR, form.notices.single().kind)
    }

    /** Saving and restoring (app in the background) gives back the same form. */
    @Test
    fun savedFormComesBackTheSame() {
        val form = SurveyForm.example().copy(
            fitDepth = true,
            anchorOn = true,
            anchorLat = "-0.0",
            anchorLon = "",
            rows = SurveyForm.example().rows + RowText("half-typed -0.", "", "x,y", DmText("1", "", false)),
            notices = listOf(Notice(Notice.Kind.WARNING, "two\nlines")),
            format = PositionFormat.DEGREES_MINUTES,
            anchorLatDm = DmText("0", "30.", false),
        )
        assertEquals(form, SurveyForm.fromStrings(form.toStrings()))
    }

    @Test
    fun plainNumbers() {
        assertEquals("4744", plain(4744.0))
        assertEquals("-0.008671", plain(-0.008671))
        assertEquals("0.00001", plain(1e-5)) // not 1.0E-5
    }
}
