/*
 * How to take good ranges: the Streamlit app's SURVEY_GUIDANCE
 * (python/src/releasefinder/app.py), as a section that opens and closes at
 * the top of the Survey tab. The advice on the Result tab refers to it.
 */
package io.github.pamol.releasefinder

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

/** The points of the guidance: a short rule, then why. */
val SURVEY_GUIDANCE = listOf(
    "1. Steam out to at least 1.5 times the depth." to
        "A range error moves the position by the slant range divided by the horizontal " +
        "distance. At 0.4 times the depth that is 2.7 times the range error; at 1.5 times " +
        "the depth, only 1.2 times. Going further gains little.",
    "2. Surround the release." to
        "Take ranges from at least three directions, ideally all round. Ranges from one " +
        "side only leave the position poorly fixed across the track, or even mirrored to " +
        "the other side of it.",
    "3. Add a range from nearly overhead if the depth is uncertain." to
        "It measures the depth almost directly (switch on \"Fit the depth from the ranges\").",
    "4. Enter the transducer's position, not the GPS antenna's." to
        "On many ships the antenna is tens of metres from the transducer. Measure the " +
        "offset (forward and to starboard) and correct for it, or have the ship's system " +
        "report the transducer's position.",
    "5. Note the position at the moment of each ping." to
        "The sound takes about 6 s to reach a release at 4500 m and come back. Stop the " +
        "ship, or log the position at the ping time: a position written down a minute " +
        "later may be tens of metres away.",
    "6. Set the typical range error." to
        "Under Options, set it to what your deck unit achieves, usually a few metres. " +
        "It sets the size of the error ellipse.",
)

/** The guidance, closed at first; tap the title to open or close it. */
@Composable
fun SurveyGuidance() {
    var open by rememberSaveable { mutableStateOf(false) }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(
                Modifier
                    .fillMaxWidth()
                    .toggleable(value = open, role = Role.Button, onValueChange = { open = it })
                    .semantics { heading() },
            ) {
                Text(
                    "Survey guidance: how to take good ranges",
                    Modifier.weight(1f),
                    style = MaterialTheme.typography.titleSmall,
                )
                Text(if (open) "Hide" else "Show", style = MaterialTheme.typography.labelLarge)
            }
            if (open) {
                SURVEY_GUIDANCE.forEach { (rule, why) ->
                    Column {
                        Text(rule, style = MaterialTheme.typography.bodyLarge)
                        Text(why, style = MaterialTheme.typography.bodyMedium)
                    }
                }
            }
        }
    }
}
