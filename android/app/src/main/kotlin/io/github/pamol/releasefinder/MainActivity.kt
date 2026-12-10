package io.github.pamol.releasefinder

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp

/** The app's only activity. Android creates it when the app starts. */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme {
                ReleaseFinderApp()
            }
        }
    }
}

/**
 * How Android keeps a SurveyForm while the app is in the background, or
 * while the phone turns: as the list of strings SurveyForm.toStrings makes.
 */
private val SurveyFormSaver = Saver<SurveyForm, ArrayList<String>>(
    save = { it.toStrings() },
    restore = { SurveyForm.fromStrings(it) },
)

/** The whole app: a Survey tab and a Result tab. */
@Composable
fun ReleaseFinderApp() {
    // rememberSaveable, not remember: the form survives the phone turning
    // and Android closing the app in the background.
    var form by rememberSaveable(stateSaver = SurveyFormSaver) { mutableStateOf(SurveyForm.example()) }
    var tab by rememberSaveable { mutableIntStateOf(0) }

    // Opens Android's file picker; the lambda runs with the picked file's
    // address when the user comes back (null if they cancelled).
    val resolver = LocalContext.current.contentResolver
    val openCsv = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) form = form.withFile(openSurveyFile(resolver, uri))
    }

    Scaffold(
        topBar = {
            PrimaryTabRow(selectedTabIndex = tab, modifier = Modifier.statusBarsPadding()) {
                Tab(selected = tab == 0, onClick = { tab = 0 }, text = { Text("Survey") })
                Tab(selected = tab == 1, onClick = { tab = 1 }, text = { Text("Result") })
            }
        },
    ) { innerPadding ->
        val content = Modifier.padding(innerPadding).consumeWindowInsets(innerPadding)
        when (tab) {
            0 -> SurveyTab(form, onChange = { form = it }, onOpenCsv = { openCsv.launch(CSV_TYPES) }, modifier = content)
            else -> ResultPlaceholder(form, content)
        }
    }
}

/** Until the Result tab is built (step 3e-3): what would be used. */
@Composable
private fun ResultPlaceholder(form: SurveyForm, modifier: Modifier) {
    Column(modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Result", style = MaterialTheme.typography.titleMedium)
        Text("${form.stations().size} usable rows. Locating the release comes in the next step.")
    }
}

/** Shown in Android Studio's design pane, without running the app. */
@Preview(showBackground = true, heightDp = 900)
@Composable
fun ReleaseFinderAppPreview() {
    MaterialTheme {
        ReleaseFinderApp()
    }
}
