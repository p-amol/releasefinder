# releasefinder for Android

The Kotlin Android app (roadmap step 3). The maths is ported into the
`core` module (geodesy, the whole solver including the error ellipse and
geometry warnings, reading survey CSV files, and the advice). The app has
a Survey tab (ship table, depth, options, Open CSV, survey guidance) and a
Result tab (position, uncertainty, warnings, advice, map, per-ship
misfits, Save CSV and Share CSV). Positions are entered in decimal degrees
(`12.576117`) or degrees and minutes (`12 34.567`, minus for south and
west), and the result shows both. Chapters
[12](../docs/guide/12-android-project.md) to
[19](../docs/guide/19-android-save-share.md) of the guide explain the files.

| Module | Contents |
|---|---|
| `app` | The Android app: screens and Android code. The screens' state and rules (`SurveyForm.kt`) are plain Kotlin with unit tests that run on the computer. |
| `core` | The maths in plain Kotlin, without Android, ported from `python/`. Its tests run on the computer. |

## What you need

- **Android Studio** (it installs the Android SDK), or the SDK command-line
  tools.
- SDK platform **37.2** (`platforms;android-37.2`). Android Studio installs
  it when you sync the project; from the terminal:
  `sdkmanager "platforms;android-37.2"`.
- Gradle is not installed separately: `./gradlew` downloads the version the
  project names (checked against its SHA-256 sum).

## Build and run

In Android Studio: **File → Open**, choose this `android/` folder, wait for
the sync to finish, then press **Run** with a virtual or real phone selected.

From the terminal, in this folder:

```bash
./gradlew assembleDebug        # build app/build/outputs/apk/debug/app-debug.apk
./gradlew installDebug         # build and install on the connected phone or emulator
./gradlew :core:test           # run the maths tests (seconds, no emulator)
./gradlew :app:testDebugUnitTest  # the app's unit tests (no emulator either)
./gradlew build                # build everything, run all tests and Android Lint
```

The terminal build needs `ANDROID_HOME` (the SDK folder, usually
`~/Android/Sdk`). No JDK needs installing: `gradle/gradle-daemon-jvm.properties`
names the JDK Gradle runs on (25), and Gradle downloads it once into
`~/.gradle/jdks` (a few hundred MB) if the computer has no matching JDK.

## Offline

The app asks for no internet permission, so it cannot reach the network
(roadmap requirement). Keep it that way: everything it needs ships inside the
app.
