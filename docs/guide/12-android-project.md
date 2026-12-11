# 12. The Android project

This chapter is about `android/`: how an Android app is built, and what
each file of the (still empty) project does. The solver port comes in later
chapters; here the app only shows its name. If you know Python packaging
(chapter 11), many ideas will look familiar under other names.

## The tools, and who does what

| Tool | What it is | Python counterpart |
|---|---|---|
| **JDK** (Java Development Kit) | Runs Gradle and the Kotlin compiler; includes `javac` | the Python interpreter |
| **Android SDK** (`~/Android/Sdk`) | A folder of Android parts: the API to compile against (`platforms/`), packaging tools (`build-tools/`), `adb`, the emulator | the standard library, plus OS tools |
| **Gradle** | The build tool: reads the build files, downloads libraries, compiles, packages | `pip` + `hatchling` |
| **Android Gradle Plugin (AGP)** | Teaches Gradle to build Android apps; since AGP 9 it compiles Kotlin too | a build backend such as `hatchling` |
| **Gradle wrapper** (`gradlew`) | A small script that downloads the exact Gradle version the project names | pinning a tool version in CI |
| **Android Studio** | The IDE; uses all of the above | your editor |

Libraries (Compose, AndroidX) are downloaded by Gradle from Google's Maven
repository and Maven Central into `~/.gradle`, the way pip downloads from
PyPI. That is only at build time: the finished app carries them inside it
and needs no network.

## The files

```
android/
├── settings.gradle.kts        where plugins and libraries come from; which modules exist
├── build.gradle.kts           plugins used by the modules, with versions (not applied here)
├── gradle.properties          settings for Gradle itself (memory, caching)
├── gradle/
│   ├── libs.versions.toml     the version catalogue: every version, in one place
│   └── wrapper/
│       ├── gradle-wrapper.jar         the wrapper program (small; downloads Gradle)
│       └── gradle-wrapper.properties  which Gradle, and its SHA-256 checksum
├── gradlew, gradlew.bat       start the wrapper (Linux/macOS, Windows)
├── app/                       the app itself (screens, Android code)
│   ├── build.gradle.kts       what the app is, Android versions, libraries
│   └── src/main/
│       ├── AndroidManifest.xml          what Android needs to know before running it
│       ├── kotlin/io/github/pamol/releasefinder/
│       │   └── MainActivity.kt          the code: one screen
│       └── res/values/strings.xml       text resources (the app's name)
└── core/                      the maths, plain Kotlin without Android (chapter 13)
    ├── build.gradle.kts
    └── src/main/kotlin/…/core/Geodesy.kt, src/test/kotlin/…/core/GeodesyTest.kt
```

The `.kts` ending means the build files are written in **Kotlin script**, so
Android Studio can complete and check them like ordinary code.

### `settings.gradle.kts`

Read first. `pluginManagement` says where to find Gradle plugins (AGP is on
Google's repository, `google()`). `dependencyResolutionManagement` says where
libraries come from, and `FAIL_ON_PROJECT_REPOS` forbids a module from adding
its own, so there is exactly one list to check. `include(":app")` declares the
modules: a **module** is one buildable part. Later the solver could become a
module of its own, testable without Android.

### `gradle/libs.versions.toml`: the version catalogue

Every version lives here, under a name; build files refer to the name:
`libs.androidx.activity.compose`. Upgrading a library is a one-line change in
one file. The versions are the newest stable ones in December 2026:

| Name | Version | What |
|---|---|---|
| `agp` | 9.5.3 | Android Gradle Plugin |
| `kotlin` | 2.5.0 | Kotlin, and its Compose compiler plugin |
| `composeBom` | 2026.12.00 | Jetpack Compose, the UI toolkit |
| `activityCompose` | 1.13.0 | connects Compose to an Android screen |

The Compose libraries have no version of their own: the **BOM** (bill of
materials) is a list of Compose versions known to work together, and
`platform(libs.androidx.compose.bom)` applies it. It is the same idea as a
pip constraints file.

### `app/build.gradle.kts`

- **`namespace`**: the Kotlin package for code that the build generates.
- **`applicationId`** (`io.github.pamol.releasefinder`): the app's identity
  on a phone and in app stores. Two apps with the same id cannot both be
  installed, and it must not change once the app is published. The reversed
  domain name style (`io.github.<user>`) keeps it unique; `p-amol` becomes
  `pamol` because a hyphen is not allowed.
- **Three SDK numbers**, easily confused:
  - `compileSdk` (37.2): the Android API the code is compiled against. It
    decides which functions exist when compiling, not which phones the app
    runs on. Android now has minor versions (37.0, 37.1, 37.2); Compose
    2026.12 needs at least 37.1.
  - `minSdk` (26 = Android 8.0, 2017): the oldest Android the app installs
    on. Ship phones and tablets are often old, so this is kept low.
  - `targetSdk` (37): the Android version whose behaviour the app has been
    tested with; newer Android versions keep old behaviour for apps that
    target older versions.
- **`versionCode`** is a whole number that must increase with every
  release (1 for 0.1.0, 2 for 0.1.1, and so on); **`versionName`** (such
  as 0.1.1) is what people see. Both change with each release, together with `__version__` in
  `python/src/releasefinder/__init__.py`.
- **`compileOptions`** (Java 17): the Java bytecode version produced. Every
  Android version from `minSdk` up runs it.

### `AndroidManifest.xml`

Read by Android when installing, before any code runs. It names the app,
its theme, and its **activities** (screens). The `intent-filter` with `MAIN`
and `LAUNCHER` makes `MainActivity` the screen that the app icon opens.

What it does **not** have matters too: there is no
`<uses-permission android:name="android.permission.INTERNET"/>`. Without that
permission Android blocks all network access, which enforces the offline
requirement from `docs/roadmap.md`. You can check a built app:

```bash
~/Android/Sdk/build-tools/36.0.0/aapt2 dump permissions app/build/outputs/apk/debug/app-debug.apk
```

The only permission listed, `…DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`, is
added by AndroidX and is private to the app.

### The app icon

`android:icon="@mipmap/ic_launcher"` in the manifest names the icon. It
shows an acoustic release on the seafloor sending sound rings upwards, on
deep-sea blue. It is an **adaptive icon**
(`res/mipmap-anydpi/ic_launcher.xml`), made of layers:

- a **background** (`@color/ic_launcher_background`, in
  `res/values/ic_launcher_background.xml`);
- a **foreground** drawing (`res/drawable/ic_launcher_foreground.xml`);
- a **monochrome** copy of the drawing, which Android 13 and later recolour
  to match the wallpaper when the user chooses themed icons.

Each layer is 108 × 108 units. The launcher cuts the icon to its own shape
(circle, rounded square, …) and may move the layers slightly for effects, so
everything that matters stays inside the central circle of radius 33 (the
*safe zone*). The drawings are **vectors**: lines and shapes described as
paths (`M` move, `A` arc, `h`/`v` horizontal and vertical lines), so one
file is sharp at every screen density, and no PNGs at five sizes are
needed. Adaptive icons exist since Android 8, the app's `minSdk`, so there
is no old-style fallback either.

To replace it with your own picture, Android Studio's **File → New → Image
Asset** writes the same files from an image or a clip-art symbol.

### `MainActivity.kt`

```kotlin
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
```

- `class MainActivity : ComponentActivity()` is Kotlin for "a class that
  inherits from `ComponentActivity`", like `class MainActivity(ComponentActivity):`
  in Python.
- Android, not our code, creates the activity and calls `onCreate` when the
  screen starts. `savedInstanceState: Bundle?`: the `?` means the value may be
  `null` (Python's `None`). Kotlin makes you handle `null` before using such a
  value, which removes a whole class of crashes.
- `setContent { … }` hands the screen to **Jetpack Compose**. The braces are a
  lambda (an unnamed function) passed as the last argument.

Compose describes the screen with functions marked `@Composable`:

```kotlin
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
```

You say *what* the screen shows, not how to change it. When data changes,
Compose calls the function again and updates what differs. Streamlit works
the same way: it re-runs `app.py` from the top. `Scaffold` is a standard page
layout; `innerPadding` keeps content clear of the status bar.
`Modifier.fillMaxSize()` makes the box fill the screen; `Box` with
`Alignment.Center` centres the text.

A function marked `@Preview` is drawn in Android Studio's design pane
(**Split** view) without running the app on a phone.

## The Gradle wrapper and its checksum

`gradle/wrapper/gradle-wrapper.properties` names the Gradle version (9.9.3)
and its **SHA-256 checksum**. On first use `./gradlew` downloads that Gradle
into `~/.gradle/wrapper/` and refuses it if the checksum does not match, so a
tampered download cannot run. Everyone (you, Android Studio, CI) builds with
exactly the same Gradle.

The wrapper files were made with `gradle wrapper --gradle-version 9.9.3
--distribution-type bin --gradle-distribution-sha256-sum <sum>`, with the sum
taken from `services.gradle.org`. To upgrade later, run the same command
through the wrapper: `./gradlew wrapper --gradle-version <new> …`.

## Which Java runs Gradle: `gradle-daemon-jvm.properties`

Gradle itself is a Java program, so it needs a JDK to run on (and to compile
with). Which one used to be whatever `JAVA_HOME` pointed to, so it differed
from machine to machine. `gradle/gradle-daemon-jvm.properties` pins it, the
same way the wrapper pins Gradle:

```properties
toolchainVersion=25
toolchainUrl.LINUX.X86_64=https\://api.foojay.io/disco/v3.0/ids/…/redirect
```

- `toolchainVersion=25`: run Gradle on a JDK 25.
- `toolchainUrl.<system>.<processor>`: where to download one if this
  computer has none. foojay.io ("Friends of OpenJDK") is a catalogue of JDK
  downloads; these links lead to Eclipse Temurin, a free, widely used JDK.

Gradle first looks for a suitable JDK already installed. Ubuntu's default
Java does not count (it has no compiler, see below), so on this computer
Gradle downloaded Temurin 25.0.3 once into `~/.gradle/jdks/`. After that,
`./gradlew` works in any shell without setting anything, and CI will use the
same JDK.

Android Studio wrote this file (Settings → Build, Execution, Deployment →
Build Tools → Gradle → Gradle JDK); it can be regenerated with
`./gradlew updateDaemonJvm --jvm-version=<n>`. The download happens at build
time only: the app itself still needs no network.

## Building

```bash
cd android
./gradlew assembleDebug     # → app/build/outputs/apk/debug/app-debug.apk
./gradlew installDebug      # build and install on a connected phone or emulator
```

An **APK** (Android package) is a zip file holding the compiled code (as
`classes.dex`), resources and the manifest. A **debug** build is signed with
an automatic debug key, which is fine for testing. A **release** build for
other people needs a key of your own (later).

Two things went wrong on the first build, and are worth knowing:

1. *"Toolchain … does not provide the required capabilities:
   [JAVA_COMPILER]"*. Ubuntu's default Java is a runtime only, without
   `javac`. First fix: set `JAVA_HOME` to a full JDK, such as Android
   Studio's. Now fixed for good by `gradle-daemon-jvm.properties` (above).
2. *"Dependency … requires … compileSdk of at least 37.1"*. The newest
   Compose uses newer Android APIs than the platform the setup wizard
   installed (37.0). Fix: install platform 37.2 and compile against it.

What Gradle does on `assembleDebug`, in short: compile Kotlin to Java
bytecode, convert it to Android's format (DEX), merge the resources and the
manifests of all libraries, zip it all into an APK and sign it.

## Try it yourself

1. Open `android/` in Android Studio (**File → Open**). Wait for the sync.
2. Open `MainActivity.kt`, choose **Split** at the top right, and see the
   preview. Change `"releasefinder"` to something else: the preview updates.
3. Press **Run** (green triangle) with `Medium_Phone_API_37.0` selected; the
   emulator starts and shows the app.
4. From the terminal, look inside the APK: `unzip -l
   app/build/outputs/apk/debug/app-debug.apk | head -20`.
