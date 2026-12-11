# releasefinder for Android

The Kotlin Android app (roadmap step 3). The maths is ported into the
`core` module (geodesy, the whole solver including the error ellipse and
geometry warnings, reading survey CSV files, and the advice). The app has
a Survey tab (ship table, depth, options, Open CSV, survey guidance) and a
Result tab (position, uncertainty, warnings, advice, map, per-ship
misfits, Save CSV and Share CSV). **Positions in** chooses how positions
are typed: decimal degrees (`12.576117`, minus for south and west), or
degrees and minutes in separate fields with an N/S and E/W toggle, which
needs neither a space nor a minus key on the keypad. The result shows both
formats. Switching can change the last decimal digit (at most 0.1 m): see
[Known issues](../README.md#known-issues). Chapters
[12](../docs/guide/12-android-project.md) to
[20](../docs/guide/20-position-format.md) of the guide explain the files.

**To install the app** rather than build it, download the APK from the
[latest release](https://github.com/p-amol/releasefinder/releases/latest)
(see [Install the Android app](../README.md#install-the-android-app)).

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
./gradlew assembleRelease      # signed release APK, see "Release build" below
./gradlew :core:test           # run the maths tests (seconds, no emulator)
./gradlew :app:testDebugUnitTest  # the app's unit tests (no emulator either)
./gradlew build                # build everything, run all tests and Android Lint
```

The terminal build needs `ANDROID_HOME` (the SDK folder, usually
`~/Android/Sdk`). No JDK needs installing: `gradle/gradle-daemon-jvm.properties`
names the JDK Gradle runs on (25), and Gradle downloads it once into
`~/.gradle/jdks` (a few hundred MB) if the computer has no matching JDK.

## Release build (signed)

A release build is what the team installs: not debuggable, smaller, and
signed with the team's own **release key**. Every later version must be
signed with the same key, or phones refuse it as an update. Chapter 21 of
the guide explains why.

**1. Create the key, once** (outside this repository; `keytool` asks for a
password, choose a strong one and keep it):

```bash
mkdir -p ~/keys
keytool -genkeypair -v -keystore ~/keys/releasefinder-release.jks \
  -storetype PKCS12 -alias releasefinder -keyalg RSA -keysize 4096 \
  -validity 10000 -dname "CN=releasefinder"
```

**Back up `~/keys/releasefinder-release.jks` and its password** somewhere
safe and separate (a password manager, an encrypted USB stick). If the key
is lost, no update can be installed over the app any more; every phone
would have to uninstall it first.

**2. Tell Gradle where it is**, in `~/.gradle/gradle.properties` (in your
home folder, not in this repository):

```properties
releasefinderStoreFile=/home/<you>/keys/releasefinder-release.jks
releasefinderStorePassword=<the password>
releasefinderKeyAlias=releasefinder
releasefinderKeyPassword=<the password>
```

With a PKCS12 key store the key password is the store password. Use the
full path (Gradle does not expand `~`). Keep the file private:
`chmod 600 ~/.gradle/gradle.properties`.

**3. Build and install:**

```bash
./gradlew assembleRelease      # app/build/outputs/apk/release/app-release.apk
adb install app/build/outputs/apk/release/app-release.apk
```

Without the four properties (on CI, for example) `assembleRelease` still
works but makes `app-release-unsigned.apk`, which no phone installs.

A phone that has the debug build must uninstall it once before the first
release build: the two are signed with different keys. After that, each new
release installs over the last one.

The release build is shrunk by R8 (about 1.3 MB instead of 8.8 MB). R8 can
remove code that is only found at run time, which unit tests do not catch,
so try each release APK on a phone or emulator before handing it out. Keep
the `app/build/outputs/mapping/release/mapping.txt` of every APK you hand
out: it turns the renamed names in a crash report back into real ones
(guide chapter 22).

## Offline

The app asks for no internet permission, so it cannot reach the network
(roadmap requirement). Keep it that way: everything it needs ships inside the
app.
