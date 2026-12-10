# releasefinder for Android

The Kotlin Android app (roadmap step 3). So far the app only shows its name;
the maths is being ported into the `core` module (geodesy done, solver next).
Chapters [12](../docs/guide/12-android-project.md) and
[13](../docs/guide/13-kotlin-geodesy.md) of the guide explain the files.

| Module | Contents |
|---|---|
| `app` | The Android app: screens and Android code. |
| `core` | The maths in plain Kotlin, without Android, ported from `python/`. Its tests run on the computer. |

## What you need

- **Android Studio** (it brings a JDK and installs the Android SDK), or the
  SDK command-line tools and a JDK 17 or newer with its compiler (`javac`).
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
./gradlew build                # build everything, run all tests and Android Lint
```

The terminal build needs `ANDROID_HOME` (the SDK folder, usually
`~/Android/Sdk`) and a full JDK in `JAVA_HOME`. Ubuntu's default Java is only
a runtime, without `javac`; Android Studio's JDK works:

```bash
export JAVA_HOME=/snap/android-studio/current/jbr   # Android Studio from snap
```

## Offline

The app asks for no internet permission, so it cannot reach the network
(roadmap requirement). Keep it that way: everything it needs ships inside the
app.
