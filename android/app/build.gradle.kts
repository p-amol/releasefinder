// Build file of the app module: what it is, which Android versions it
// supports, and which libraries it uses.
plugins {
    // Builds an installable app (APK). Since AGP 9 it compiles Kotlin too.
    alias(libs.plugins.android.application)
    // The Compose compiler plugin turns @Composable functions into UI code.
    alias(libs.plugins.kotlin.compose)
}

android {
    // Package of the generated R class (resource ids) and BuildConfig.
    namespace = "io.github.pamol.releasefinder"
    // The Android API the code is compiled against: 37.2, the newest stable
    // platform. Compose needs at least 37.1. Changes nothing on the phone.
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        // The app's identity on a device and in app stores. Must not change
        // once the app has been published.
        applicationId = "io.github.pamol.releasefinder"
        // Oldest Android the app runs on: 26 is Android 8.0 (2017).
        minSdk = 26
        // The Android version whose behaviour the app has been tested with.
        targetSdk = 37
        versionCode = 1
        versionName = "0.1.0"
    }

    buildFeatures {
        compose = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    // Unit tests (src/test) run on the computer's JVM, with JUnit 6 as in core.
    testOptions {
        unitTests.all { it.useJUnitPlatform() }
    }
}

dependencies {
    // The maths and the CSV reading, kept free of Android.
    implementation(project(":core"))

    // The BOM ("bill of materials") picks matching versions for all Compose
    // libraries, so they need no version of their own below.
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.activity.compose)
    // FileProvider, to share the results CSV with other apps.
    implementation(libs.androidx.core)
    // Previews in Android Studio; only in debug builds.
    debugImplementation(libs.androidx.compose.ui.tooling)

    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.platform.launcher)
}
