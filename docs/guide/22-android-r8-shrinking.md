# 22. Shrinking the release build with R8

The signed release APK of chapter 21 was 8.8 MB, for an app whose own code
is a few thousand lines. Almost all of it was library code the app never
calls. This chapter explains **R8**, the tool that removes it, and what to
watch for when it is on.

This chapter assumes chapter 21.

| File | Does |
|---|---|
| `android/app/build.gradle.kts` | `isMinifyEnabled`, `isShrinkResources` and `proguardFiles` in `buildTypes.release` |
| `app/build/outputs/mapping/release/mapping.txt` | Made by each release build: the old name of every renamed class and method |

## Where the 8.8 MB came from

Compose and Material 3 are large libraries: every widget, every icon set,
every animation. The app uses a small part of them, but without shrinking
the APK carries all of it. The debug build carries even more (chapter 21).

## What R8 does

R8 runs on the release build only, after Kotlin has been compiled, in four
steps:

1. **Shrinking** (*tree shaking*): starting from the entry points (the
   activity Android starts, and anything else Android looks up by name), R8
   follows every call and keeps only the code reached. The rest is removed.
2. **Optimising**: it inlines small functions, removes code whose result is
   never used and simplifies what is left.
3. **Renaming** (*minification* or *obfuscation*): it gives the classes and
   methods short names. `io.github.pamol.releasefinder.core.SolverKt`
   becomes `h71`. Short names make the file smaller.
4. **Resource shrinking**: after the code, unused resources (images,
   strings, layouts from the libraries) are removed too.

The result here:

| Build | Size |
|---|---|
| Debug | 12.6 MB |
| Release, before R8 | 8.8 MB |
| Release, with R8 | 1.3 MB |

A smaller APK is quicker to send to the team and to install, and the app
starts a little faster because there is less code to load.

## The three lines

```kotlin
release {
    isMinifyEnabled = true
    isShrinkResources = true
    proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
}
```

`isMinifyEnabled` switches on R8 (the name dates from its predecessor,
ProGuard, which only renamed). `isShrinkResources` adds step 4.
`proguardFiles` lists the **keep rules**: the standard Android rules
that come with the Android Gradle Plugin. A project with reflection would
add its own `proguard-rules.pro` here.

## Keep rules, and why this app needs none of its own

R8 can only follow calls that are written in the code. Code that is found
**by name at run time** looks unused to R8, and it removes or renames it.
Then the app crashes on the phone even though it built without an error.
That happens with:

- **Reflection**: looking up a class or method from a string, such as
  `Class.forName("...")`.
- Libraries that turn JSON into objects by reading field names at run time.
- Classes named in the manifest, such as the activity and the
  `FileProvider` used for sharing.

A **keep rule** tells R8 not to remove or rename something. The manifest's
classes are kept automatically: the build writes rules for them. Their list
is in `app/build/outputs/mapping/release/seeds.txt`, which starts with
`MainActivity` and `FileProvider`. This app uses no reflection, and its JSON
library (kotlinx.serialization) is used only in tests, which R8 never sees.
So the standard rules are enough.

## Checking it on a device

Unit tests run on the computer against the unshrunk code, so they cannot
catch a mistake by R8. The shrunk APK has to be tried on a phone or
emulator. When R8 was switched on, these were tried:

- the Survey tab draws; switching between decimal degrees and degrees and
  minutes; the survey guidance opens and closes;
- **Locate** on the example gives 0.003617°N, 77.362780°E (misfit 12.6 m),
  as the Python app does, and the map draws;
- **Share CSV** opens the share sheet with `release_position.csv`,
  through the `FileProvider`; **Save CSV** and **Open CSV** open the system
  file picker;
- the system log (`adb logcat`) shows no crash and no
  `ClassNotFoundException` or `NoSuchMethodError`, the usual signs of
  something R8 removed.

When a new library or feature is added, try the release build on a device
again before handing it out.

## Crash reports and `mapping.txt`

Because of the renaming, a crash in a release build reports something like
`at h71.a(SourceFile:12)` instead of a real class and method name. Each
release build writes `mapping.txt`, which maps the short names back.
The Android SDK's `retrace` turns such a report into real names:

```bash
~/Android/Sdk/cmdline-tools/latest/bin/retrace \
  app/build/outputs/mapping/release/mapping.txt crash.txt
```

The mapping is different for every build, and the next build overwrites it.
**Keep the `mapping.txt` of each APK you hand out**, for example as an
asset on that version's GitHub release, next to the APK. Without it a crash
report from the field is hard to read. Unlike the key, it is no secret: it
only names the app's own, open code.

## Try it yourself

Compare the two builds' sizes:

```bash
./gradlew assembleRelease
ls -l app/build/outputs/apk/release/app-release.apk
```

Then set `isMinifyEnabled = false` and `isShrinkResources = false`, build
again and compare (Gradle refuses `isShrinkResources` without
`isMinifyEnabled`, since unused resources are found through unused code).
Look at `usage.txt` in the mapping folder: it lists everything R8 removed,
tens of thousands of lines. Set both back to `true` afterwards.
