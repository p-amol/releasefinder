# releasefinder for Android

The Kotlin Android app (roadmap step 3). So far it is an empty project that
builds and shows the app's name; the solver port comes next. Chapter 12 of
the [guide](../docs/guide/12-android-project.md) explains every file.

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
```

The terminal build needs `ANDROID_HOME` (the SDK folder, usually
`~/Android/Sdk`). No JDK needs installing: `gradle/gradle-daemon-jvm.properties`
names the JDK Gradle runs on (25), and Gradle downloads it once into
`~/.gradle/jdks` (a few hundred MB) if the computer has no matching JDK.

## Offline

The app asks for no internet permission, so it cannot reach the network
(roadmap requirement). Keep it that way: everything it needs ships inside the
app.
