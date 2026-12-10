package io.github.pamol.releasefinder

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview

/** The app's only screen (for now). Android creates it when the app starts. */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme {
                Placeholder()
            }
        }
    }
}

/** A screen that only shows the app's name. */
@Composable
fun Placeholder() {
    Scaffold { innerPadding ->
        Box(
            modifier = Modifier.fillMaxSize().padding(innerPadding),
            contentAlignment = Alignment.Center,
        ) {
            Text("releasefinder", style = MaterialTheme.typography.headlineMedium)
        }
    }
}

/** Shown in Android Studio's design pane, without running the app. */
@Preview(showBackground = true)
@Composable
fun PlaceholderPreview() {
    MaterialTheme {
        Placeholder()
    }
}
