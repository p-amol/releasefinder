/*
 * The Result tab: the release position for the survey as it is now on the
 * Survey tab, with its uncertainty, warnings, advice, map and per-ship
 * misfits.
 * The content comes from SurveyForm.locate() (ResultReport.kt); this file
 * only draws it. See chapter 17 of the guide.
 */
package io.github.pamol.releasefinder

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

@Composable
fun ResultTab(form: SurveyForm, modifier: Modifier = Modifier) {
    // Solve again only when the form changes, not on every redraw.
    val outcome = remember(form) { form.locate() }
    Column(
        modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        when (outcome) {
            is Outcome.NotReady -> {
                Heading("Not ready yet")
                Text("Complete the Survey tab:")
                outcome.reasons.forEach { NoticeCard(Notice.Kind.WARNING, it) }
            }
            is Outcome.Failed -> NoticeCard(Notice.Kind.ERROR, outcome.message)
            is Outcome.Located -> Located(outcome.report)
        }
    }
}

@Composable
private fun Located(report: ResultReport) {
    Heading("Release position")
    // Long-press to select and copy the position, e.g. into a message.
    SelectionContainer {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Metric("Latitude", report.latitude, Modifier.weight(1f))
                Metric("Longitude", report.longitude, Modifier.weight(1f))
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Metric(report.depthLabel, report.depth, Modifier.weight(1f))
                Metric("RMS misfit", report.rms, Modifier.weight(1f))
            }
            report.anchorDistance?.let { Metric("Distance from anchor drop", it, Modifier.fillMaxWidth()) }
        }
    }
    report.notices.forEach { NoticeCard(it.kind, it.text) }

    Heading("Map")
    SurveyMap(report.map, report.fix.lat, report.fix.lon, report.rangeSigmaM)

    Heading("Ships")
    ShipTable(report.ships)
}

/** A labelled value in a card, like Streamlit's st.metric. */
@Composable
private fun Metric(label: String, value: String, modifier: Modifier) {
    Card(modifier) {
        Column(Modifier.padding(12.dp)) {
            Text(label, style = MaterialTheme.typography.labelMedium)
            Text(value, style = MaterialTheme.typography.titleLarge)
        }
    }
}

/** Measured and predicted range and the misfit for each ship. */
@Composable
private fun ShipTable(ships: List<ShipLine>) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        TableRow(listOf("Ship", "Measured (km)", "Predicted (km)", "Misfit (m)"), header = true)
        ships.forEach { TableRow(listOf(it.ship, it.measuredKm, it.predictedKm, it.misfitM), header = false) }
    }
}

@Composable
private fun TableRow(cells: List<String>, header: Boolean) {
    // A screen reader reads each row as one item: "1, 5.139, 5.149, -9.7".
    Row(Modifier.fillMaxWidth().semantics(mergeDescendants = true) {}) {
        cells.forEachIndexed { i, cell ->
            Text(
                cell,
                Modifier.weight(if (i == 0) 0.6f else 1f),
                style = if (header) MaterialTheme.typography.labelMedium else MaterialTheme.typography.bodyMedium,
                textAlign = if (i == 0) TextAlign.Start else TextAlign.End,
            )
        }
    }
}
