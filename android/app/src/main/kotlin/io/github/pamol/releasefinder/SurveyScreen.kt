/*
 * The Survey tab: the ship table, the release depth and the options, the
 * phone version of the Streamlit app's sidebar and table. Locate at the
 * bottom switches to the Result tab. It draws a
 * SurveyForm (SurveyForm.kt) and reports every change as a new one through
 * onChange; it keeps no state of its own. See chapter 16 of the guide.
 */
package io.github.pamol.releasefinder

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp

@Composable
fun SurveyTab(
    form: SurveyForm,
    onChange: (SurveyForm) -> Unit,
    onOpenCsv: () -> Unit,
    onLocate: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier
            .fillMaxSize()
            .imePadding() // keep the field being typed in above the keyboard
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        SurveyGuidance()
        Heading("Ship positions and ranges")
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = onOpenCsv) { Text("Open CSV") }
            OutlinedButton(onClick = {
                val example = SurveyForm.example()
                onChange(form.copy(rows = example.rows, depthM = example.depthM, notices = emptyList()))
            }) { Text("Example") }
            OutlinedButton(onClick = {
                onChange(form.copy(rows = SurveyForm.empty().rows, notices = emptyList()))
            }) { Text("Clear") }
        }
        form.notices.forEach { NoticeCard(it.kind, it.text) }

        Text(
            "Positions in decimal degrees (12.5761) or degrees and minutes with a " +
                "space between them (12 34.567); minus for south and west.",
            style = MaterialTheme.typography.bodySmall,
        )
        ShipTable(form, onChange)

        form.rowProblems()?.let { NoticeCard(Notice.Kind.WARNING, it) }
        form.rowCountWarning()?.let { NoticeCard(Notice.Kind.WARNING, it) }

        Heading("Release depth")
        NumberField(
            value = form.depthM,
            onValueChange = { onChange(form.copy(depthM = it)) },
            label = "Depth of the release below the transducer (m)",
            error = form.depthError(),
            help = "Water depth minus the release's height above the seabed minus " +
                "the transducer's depth below the surface.",
        )
        SwitchRow(
            text = "Fit the depth from the ranges",
            help = "Needs at least 4 ranges. The depth above is then only a starting guess.",
            checked = form.fitDepth,
            onCheckedChange = { onChange(form.copy(fitDepth = it)) },
        )

        Heading("Options")
        NumberField(
            value = form.rangeSigmaM,
            onValueChange = { onChange(form.copy(rangeSigmaM = it)) },
            label = "Typical range error (m)",
            error = form.rangeSigmaError(),
            help = "The random error of one slant range. Sets the size of the " +
                "error ellipse and the geometry warnings.",
        )
        SwitchRow(
            text = "Fit a sound-speed factor",
            help = "For a deck unit whose assumed sound speed is off. Needs at " +
                "least 4 ranges (5 when the depth is fitted too).",
            checked = form.fitSoundSpeed,
            onCheckedChange = { onChange(form.copy(fitSoundSpeed = it)) },
        )
        SwitchRow(
            text = "Anchor-drop position",
            help = "Where the mooring was dropped, to show how far the release is from it.",
            checked = form.anchorOn,
            onCheckedChange = { onChange(form.copy(anchorOn = it)) },
        )
        if (form.anchorOn) {
            NumberField(
                form.anchorLat, { onChange(form.copy(anchorLat = it)) }, "Latitude", form.anchorLatError(),
                help = "e.g. 12.5761 or 12 34.567; minus for south",
            )
            NumberField(
                form.anchorLon, { onChange(form.copy(anchorLon = it)) }, "Longitude", form.anchorLonError(),
                help = "e.g. 77.3760 or 77 22.559; minus for west",
            )
        }

        Button(onClick = onLocate, modifier = Modifier.fillMaxWidth()) { Text("Locate") }
    }
}

/**
 * One line per ship: latitude, longitude and slant range, and a delete
 * button. The column names are written once, above the table (a label in
 * each field would not fit a phone's width); screen readers get a name for
 * each field instead ("Row 2, latitude").
 */
@Composable
private fun ShipTable(form: SurveyForm, onChange: (SurveyForm) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            Spacer(Modifier.width(20.dp))
            for (name in listOf("Lat (°)", "Lon (°)", "Range (km)")) {
                Text(
                    name,
                    Modifier.weight(1f).clearAndSetSemantics {}, // fields say it instead
                    style = MaterialTheme.typography.labelMedium,
                )
            }
            Spacer(Modifier.width(48.dp)) // above the delete buttons
        }
        form.rows.forEachIndexed { i, row ->
            Row(
                horizontalArrangement = Arrangement.spacedBy(4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("${i + 1}", Modifier.width(20.dp), style = MaterialTheme.typography.labelMedium)
                Cell(row.lat, "Row ${i + 1}, latitude", Modifier.weight(1f)) {
                    onChange(form.withRow(i, row.copy(lat = it)))
                }
                Cell(row.lon, "Row ${i + 1}, longitude", Modifier.weight(1f)) {
                    onChange(form.withRow(i, row.copy(lon = it)))
                }
                Cell(row.rangeKm, "Row ${i + 1}, slant range in kilometres", Modifier.weight(1f)) {
                    onChange(form.withRow(i, row.copy(rangeKm = it)))
                }
                IconButton(
                    onClick = { onChange(form.withoutRow(i)) },
                    modifier = Modifier.semantics { contentDescription = "Delete row ${i + 1}" },
                ) { Text("✕") }
            }
        }
        TextButton(onClick = { onChange(form.withNewRow()) }) { Text("Add row") }
    }
}

/** A narrow number field for the ship table, with [name] for screen readers. */
@Composable
private fun Cell(value: String, name: String, modifier: Modifier, onValueChange: (String) -> Unit) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier.semantics { contentDescription = name },
        singleLine = true,
        textStyle = MaterialTheme.typography.bodyMedium,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal, imeAction = ImeAction.Next),
    )
}

/** A full-width number field, with an error or a help line under it. */
@Composable
private fun NumberField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    error: String?,
    help: String? = null,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = Modifier.fillMaxWidth(),
        label = { Text(label) },
        singleLine = true,
        isError = error != null,
        supportingText = (error ?: help)?.let { { Text(it) } },
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal, imeAction = ImeAction.Next),
    )
}

/** A switch with its label and help; the whole row can be tapped. */
@Composable
private fun SwitchRow(text: String, help: String, checked: Boolean, onCheckedChange: (Boolean) -> Unit) {
    Row(
        Modifier
            .fillMaxWidth()
            .toggleable(value = checked, role = Role.Switch, onValueChange = onCheckedChange),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f).padding(end = 12.dp)) {
            Text(text, style = MaterialTheme.typography.bodyLarge)
            Text(help, style = MaterialTheme.typography.bodySmall)
        }
        Switch(checked = checked, onCheckedChange = null) // the row handles taps
    }
}

/** A message in a coloured box, in the theme's colours for information, warnings and errors. */
@Composable
fun NoticeCard(kind: Notice.Kind, text: String) {
    val colors = MaterialTheme.colorScheme
    val (container, content) = when (kind) {
        Notice.Kind.INFO -> colors.secondaryContainer to colors.onSecondaryContainer
        Notice.Kind.WARNING -> colors.tertiaryContainer to colors.onTertiaryContainer
        Notice.Kind.ERROR -> colors.errorContainer to colors.onErrorContainer
    }
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = container, contentColor = content),
    ) {
        Text(text, Modifier.padding(12.dp), style = MaterialTheme.typography.bodyMedium)
    }
}

/** A section title; screen readers can jump between headings. */
@Composable
fun Heading(text: String) {
    Text(text, Modifier.semantics { heading() }, style = MaterialTheme.typography.titleMedium)
}
