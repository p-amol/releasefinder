/*
 * The Guide tab: what to measure and enter, in two pictures, and how to take
 * good ranges (the Streamlit app's SURVEY_IMAGES and SURVEY_GUIDANCE in
 * python/src/releasefinder/app.py). The advice on the Result tab refers to it.
 */
package io.github.pamol.releasefinder

import androidx.annotation.DrawableRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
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
        "It measures the depth almost directly. Switch on \"Fit the depth from the ranges\": a " +
        "rough depth, such as the charted one, is then enough. " +
        "At a deployment, take the range once the mooring has landed, when repeated ranges stop " +
        "changing, and note the ship's position then. On its own it cannot find the mooring.",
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

/** The privacy policy in short. Google Play wants it in the app too; keep it true to PRIVACY.md. */
const val PRIVACY =
    "This app collects no data and sends nothing to the developer. It cannot use the internet " +
        "and never reads the phone's location. What you enter stays on the phone unless you save " +
        "or share the results yourself.\n" +
        "Full policy: github.com/p-amol/releasefinder/blob/main/PRIVACY.md"

/** The pictures (drawn by docs/images/make_survey_images.py), the advice, then privacy. */
@Composable
fun GuideTab(modifier: Modifier = Modifier) {
    Column(
        modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Heading("What to measure and enter")
        Picture(
            R.drawable.survey_deployment,
            "At deployment: enter the anchor-drop position and the release depth. Not to scale.",
            "Side view of a deployment. The ship is at the anchor-drop position; the mooring lands" +
            " a few hundred metres away. You enter the anchor-drop position and the release depth: " +
            "echo-sounder water depth minus the release's height above the seabed minus the " +
            "transducer's depth below the surface. A slant range from here, after landing, is " +
            "optional.",
        )
        Picture(
            R.drawable.survey_recovery,
            "Before recovery: range from all round. Not to scale.",
            "Four ship positions around the anchor drop, about 1.5 times the depth away. You enter" +
            " the latitude, longitude and slant range at each; the app finds the release where the" +
            " ranges meet, away from the anchor drop. At least 3 positions, 4 or more to check the" +
            " result.",
        )
        Heading("How to take good ranges")
        SURVEY_GUIDANCE.forEach { (rule, why) ->
            Column {
                Text(rule, style = MaterialTheme.typography.bodyLarge)
                Text(why, style = MaterialTheme.typography.bodyMedium)
            }
        }
        Heading("Privacy")
        Text(PRIVACY, style = MaterialTheme.typography.bodyMedium)
    }
}

/** A picture as wide as the screen (up to a limit, for a phone on its side) and its caption. */
@Composable
private fun Picture(@DrawableRes image: Int, caption: String, description: String) {
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
        Image(
            painterResource(image),
            contentDescription = description,
            modifier = Modifier.widthIn(max = 480.dp).fillMaxWidth(),
            contentScale = ContentScale.FillWidth,
        )
        Text(caption, style = MaterialTheme.typography.bodySmall)
    }
}
