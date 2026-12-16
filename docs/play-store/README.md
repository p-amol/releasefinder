# Google Play store page

The text and images for the app's page on Google Play, ready to paste and
upload in Play Console. The app is not on Google Play yet.

## Text

**App name** (at most 30 characters)

```text
releasefinder: mooring locator
```

**Short description** (at most 80 characters)

```text
Find an acoustic release on the seabed from ship slant ranges. Works offline.
```

**Full description** (at most 4000 characters)

```text
releasefinder calculates where an acoustic release, and the mooring it holds, landed on the seabed. Enter the ship's position and the slant range from your deck unit at three or more places, and the app finds the position that fits them best. The aim is to bring the ship close enough to sight the buoy when it surfaces.

• Type in ranges or open a CSV file
• Decimal degrees, or degrees and minutes
• Uses the depth you enter, or fits it from the ranges
• Shows the likely error, and warns when the ship positions make the result unreliable
• Map of the ship positions, range circles and result
• Save or share the result as a CSV file
• Illustrated guide to taking good ranges

Made for work at sea: it needs no internet, has no ads and collects no data.

You need an acoustic deck unit to measure the ranges. The app does not connect to it or measure ranges itself. It is a calculation aid, not a navigation instrument: check the results, and do not use them to navigate the ship.

Free and open source: github.com/p-amol/releasefinder
```

## Images

| File | For |
|---|---|
| `icon.png` | App icon, 512 × 512 |
| `banner.png` | Feature graphic, 1024 × 500 |
| `screenshot-1-survey.png` to `screenshot-5-guide-depth.png` | Phone screenshots, 1080 × 2400, in this order |

`make_images.py` draws the icon and the banner. The screenshots were taken on
the Android emulator with the app's example survey. Take them again when the
screens change.

## Other answers

| Question | Answer |
|---|---|
| App or game, category | App, Tools |
| Free or paid | Free |
| Privacy policy | <https://github.com/p-amol/releasefinder/blob/main/PRIVACY.md> |
| Contact email | <pamol.dev@gmail.com> |
| Ads | No |
| Data safety | Collects no data, shares no data |
| Sign-in needed for review | No, every part of the app is open |
| Target age | 18 and over: it is a tool for work at sea |
