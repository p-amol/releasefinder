# 21. Signing a release build

Until now the phone app was installed as a **debug build**. This chapter
explains the **release build** that the team installs instead, what its
signature is for, and why the key behind it must never be lost.

This chapter assumes chapter 12.

| File | Does |
|---|---|
| `android/app/build.gradle.kts` | `releaseSigning`, `signingConfigs`, `buildTypes.release` |
| `~/.gradle/gradle.properties` (your home folder, not the repository) | Where the key is, and its passwords |
| `.gitignore` | Ignores `*.jks` and `*.keystore`, so a key cannot be committed by accident |

## Debug and release builds

Gradle builds the same code in two **build types**:

| | Debug | Release |
|---|---|---|
| Made by | `assembleDebug`, `installDebug`, Android Studio's Run | `assembleRelease` |
| Debuggable | yes: a debugger can attach and inspect it | no |
| Signed with | a debug key Android Studio made on this computer (`~/.android/debug.keystore`) | the team's release key |
| Size here | 12.6 MB | 8.8 MB before shrinking, 1.3 MB after |

The release build is smaller even before any shrinking, because the debug
build carries extra code and data for debugging and for Android Studio's
previews. Chapter 22 explains the shrinking (R8).

## What the signature is for

Android installs only **signed** APKs. A signature is made with a private
**key**; anyone can check it with the matching public **certificate**, which
travels inside the APK. Android uses it for one rule above all:

> An update installs over an app only if it is signed with the same key.

That stops anyone else from shipping an "update" to your app. It also means:

- **Lose the key, and the app can never be updated again.** Every phone
  would have to uninstall it and install a new app under a new key. So the
  key file and its password are backed up, separately, and kept safe.
- **The debug key is per computer.** A debug build from another computer (or
  from CI) is signed with a different debug key, so it will not install over
  yours. That is why the team needs one release key, shared by whoever
  builds releases.
- On Google Play there is a safety net: with *Play App Signing*, Google keeps
  the key that signs what phones receive, and your own key is only an
  *upload key*, which Google can reset if it is lost. Outside Play there is
  no such net.

## Keeping the key out of the repository

The key file and its passwords must never be committed: anyone who can read
the repository could then sign "updates". So the build file names only four
**Gradle properties**, and their values live elsewhere:

```kotlin
val releaseSigning = listOf(
    "releasefinderStoreFile", // absolute path of the .jks key store
    "releasefinderStorePassword",
    "releasefinderKeyAlias",
    "releasefinderKeyPassword",
).associateWith { providers.gradleProperty(it).orNull }
```

`providers.gradleProperty` looks in several places, in order, including:

- `-Pname=value` on the command line;
- `~/.gradle/gradle.properties`, in your **home folder**, read by every
  Gradle build on the computer and never part of a repository;
- environment variables named `ORG_GRADLE_PROJECT_<name>`, which is how CI
  would pass them from encrypted secrets.

If all four are present, a signing configuration named `release` is created
and the release build type uses it:

```kotlin
signingConfigs {
    if (releaseSigning.values.all { it != null }) {
        create("release") { storeFile = file(...); storePassword = ...; ... }
    }
}
buildTypes {
    release { signingConfig = signingConfigs.findByName("release") }
}
```

If any is missing, `findByName` gives `null`, and the release build is made
**unsigned** (`app-release-unsigned.apk`). That is deliberate: CI, and anyone
without the key, can still run `./gradlew build` (which builds the release
type too), and nothing fails for want of a secret.

## The key store

`keytool` (part of Java) makes the key:

```bash
keytool -genkeypair -v -keystore ~/keys/releasefinder-release.jks \
  -storetype PKCS12 -alias releasefinder -keyalg RSA -keysize 4096 \
  -validity 10000 -dname "CN=releasefinder"
```

- A **key store** (`.jks`) is a password-protected file that can hold several
  keys, each under an **alias**; this one holds one, `releasefinder`.
- **PKCS12** is the standard key-store format. It has one password for the
  store and its keys, so the key password equals the store password.
- **RSA, 4096 bits**: the kind and size of key.
- **`-validity 10000`** days, about 27 years: Android checks the certificate
  only when installing, but Google Play asks for validity past 2033, and a
  long one costs nothing.
- **`-dname "CN=releasefinder"`**: the name written into the certificate.
  Phones show it nowhere; it only identifies the certificate.

## Checking a signed APK

The Android SDK's `apksigner` checks a signature and shows whose it is:

```bash
~/Android/Sdk/build-tools/36.0.0/apksigner verify -v --print-certs \
  app/build/outputs/apk/release/app-release.apk
```

"Verifies" and "Verified using v2 scheme: true" mean Android will accept it;
the certificate line shows `CN=releasefinder`. When the build was set up it
was tested this way with a throwaway key, so no real key was needed for the
test.

## Try it yourself

Make a throwaway key in a temporary folder (a test password is fine here,
never for the real key) and sign a build with it on the command line:

```bash
keytool -genkeypair -keystore /tmp/test.jks -storetype PKCS12 -alias test \
  -keyalg RSA -keysize 2048 -validity 1 -storepass testpass -dname "CN=Test"
./gradlew assembleRelease -PreleasefinderStoreFile=/tmp/test.jks \
  -PreleasefinderStorePassword=testpass -PreleasefinderKeyAlias=test \
  -PreleasefinderKeyPassword=testpass
~/Android/Sdk/build-tools/36.0.0/apksigner verify --print-certs \
  app/build/outputs/apk/release/app-release.apk
```

The certificate line shows `CN=Test`. Then delete `/tmp/test.jks`, and build
again without the `-P` options: the result is `app-release-unsigned.apk`.
