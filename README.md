# releasefinder

Locate an acoustic release (or any seafloor transponder) from slant ranges
measured by a ship at known positions.

The ship ranges to the release from several positions around the drop site.
Each range is a sphere around the ship's position; `releasefinder` finds the
seafloor position that best fits all of them and reports how far it is from
the anchor-drop position.

## What to measure

Blue is what you enter, green is what the app finds. The sketches are not to
scale. The ranges that find the mooring are those in the second picture.

<table>
<tr>
<th width="50%">Deployment</th>
<th width="50%">Before recovery</th>
</tr>
<tr valign="top">
<td width="50%"><img src="python/src/releasefinder/images/survey_deployment.png" width="100%" alt="Side view of a deployment. The ship is at the anchor-drop position; the mooring lands a few hundred metres away. You enter the anchor-drop position and the release depth: echo-sounder water depth minus the release's height above the seabed minus the transducer's depth below the surface. A slant range from here, after landing, is optional."></td>
<td width="50%"><img src="python/src/releasefinder/images/survey_recovery.png" width="100%" alt="Four ship positions around the anchor drop, about 1.5 times the depth away. You enter the latitude, longitude and slant range at each; the app finds the release where the ranges meet, away from the anchor drop. At least 3 positions, 4 or more to check the result."></td>
</tr>
<tr valign="top">
<td>Enter the anchor-drop position and one depth, the release depth; A, B and C are only for working it out. A rough depth is enough if you switch on "Fit the depth from the ranges". With the anchor-drop position, the app shows how far away the mooring landed. A slant range from here is an optional extra: take it after the mooring has landed. On its own it cannot find the mooring.</td>
<td>Range from all round, about 1.5 × the depth away. One ship moves from position to position.</td>
</tr>
</table>

## Repository layout

| Folder | Contents |
|---|---|
| `python/` | Python package `releasefinder`: solver, plots and a Streamlit app. The reference implementation. |
| `android/` | Kotlin Android app for use at sea. See [android/README.md](android/README.md). |
| `testdata/` | Survey cases with expected results, shared by the Python and Kotlin test suites so the two stay in agreement. |
| `docs/` | Roadmap, a [cruise log sheet](docs/cruise-log/README.md), the [Google Play page](docs/play-store/README.md), and a [guide to the code](docs/guide/README.md) that explains the methods step by step. |

## Install the Android app

Download the APK from the
**[latest release](https://github.com/p-amol/releasefinder/releases/latest)**
(`releasefinder-<version>.apk`, about 1.6 MB) on the phone and open it.
Android asks once to allow installing apps from the browser or file manager
used; allow it, then choose **Install**. The app needs no internet at sea,
and collects no data (see the [privacy policy](PRIVACY.md)).

Each new release installs over the last one as an update. A phone with a
debug build from Android Studio must uninstall it once first, because the
two are signed with different keys. The release notes give the signing
certificate's SHA-256 fingerprint, to check a copy received some other way.

## Python quick start

```bash
cd python
pip install -e ".[dev]"
releasefinder            # opens the Streamlit app in your browser
pytest                   # run the tests
```

See [python/README.md](python/README.md) for the input format.

## Survey tip

Range from positions spread around the drop site, ideally on a circle with a
radius of more than 1.5 × the water depth. Ranges taken close to overhead
locate the release poorly in the horizontal.

Going to sea? The [cruise log sheet](docs/cruise-log/README.md) lists what to
write down during a recovery.

## Known issues

### Limits of the method

- **Positions must be the transducer's.** Neither app corrects for the
  distance between the GPS antenna and the transducer, often tens of
  metres. Correct the positions before entering them, or the fix is off by
  about that offset (see the survey guidance in the apps).
- **The error ellipse covers random range errors only.** A wrong depth,
  sound speed or antenna offset moves the fix without enlarging the
  ellipse, so the true error can be larger than the ellipse shows. See
  [guide chapter 6](docs/guide/06-uncertainty.md).
- **Sound is taken to travel in straight lines at one speed.** Real sound
  bends with the water's sound-speed profile, most on long, slanting
  ranges. "Fit a sound-speed factor" corrects an overall scale error in
  the ranges, not the bending.
- **One release depth for the whole survey.** On a sloping seabed the
  depth at the release can differ from the sounding at the anchor drop,
  and a depth error moves the fix. Ranging from all round, at about 1.5 ×
  the water depth, makes this almost harmless. If the depth is uncertain,
  tick "Fit the depth from the ranges", which does not use the sounding.
  See the [roadmap](docs/roadmap.md) for the numbers.

### Using the apps

- **The Android app is not on Google Play.** Install the signed APK from
  the [latest release](https://github.com/p-amol/releasefinder/releases/latest)
  (see [Install the Android app](#install-the-android-app)); the phone has
  to allow installing apps from that source. Updates must be signed with
  the same release key.
- **Decimal degrees on a phone need a minus key** for south and west, and
  some phone keyboards leave it off their number keypad. Use **Positions
  in: Degrees and minutes**, which has N/S and E/W toggles instead.
- **Switching the position format can change the last decimal digit.**
  When the table is switched from decimal degrees to degrees and minutes,
  positions are rounded to 4 decimals of a minute (about 0.2 m); switching
  back gives 6 decimals of a degree. A decimal position can come back one
  unit different in its sixth decimal, at most 0.1 m: `-0.008671` becomes
  `-0.008672`. This happens once; switching again changes nothing.
  Positions typed in degrees and minutes always come back as typed. A fix
  computed after switching can differ by about 0.1 m too, far below the
  usual range errors. To keep every digit, type positions in the format
  your GPS shows and stay in it. Details in
  [guide chapter 20](docs/guide/20-position-format.md).

## License

MIT. See [LICENSE](LICENSE).
