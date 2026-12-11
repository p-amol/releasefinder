# 16. The Survey tab: Compose state and the file picker

The app now has its first real screen. It opens on a **Survey** tab with the
example survey, as the Streamlit app does. There you can type, add and delete
ship rows, open a CSV file, and set the depth and options. A **Result** tab
sits next to it; locating the release comes in the next step. This chapter
assumes chapters 9 (the Streamlit app), 12 (the Android project) and 15
(reading survey files).

The code is in `android/app/src/main/kotlin/io/github/pamol/releasefinder/`:

| File | Does |
|---|---|
| `SurveyForm.kt` | What the tab holds and the rules about it. Plain Kotlin, unit-tested |
| `SurveyScreen.kt` | Draws a `SurveyForm`: the table, fields and switches |
| `SurveyFiles.kt` | Reads the file the user picked (Android-specific) |
| `MainActivity.kt` | The two tabs; keeps the form; launches the file picker |

## The idea: state in one place, the screen only draws it

In Streamlit the whole script reruns on every click, and each widget returns
its current value (chapter 9). Jetpack Compose works in a similar way. A
`@Composable` function describes the screen *for the current data*. When the
data changes, Compose calls the function again and updates only what
changed on screen. This is called *recomposition*.

So the question is where the data lives. Here it is all in one immutable
object, `SurveyForm`:

```kotlin
data class SurveyForm(
    val rows: List<RowText>,   // each row: lat, lon, rangeKm, as typed
    val depthM: String,
    val fitDepth: Boolean = false,
    ...
)
```

`SurveyTab(form, onChange)` draws it. When the user changes anything, the
tab does not change the form in place; it hands a **new** form to
`onChange`:

```kotlin
onValueChange = { onChange(form.copy(depthM = it)) }
```

`MainActivity` stores that new form, and Compose redraws. This pattern is
called *state hoisting*: the state is lifted out of the screen into its
caller. It has two benefits:

- **The rules can be tested without a phone.** `SurveyForm.kt` imports no
  Android and no Compose. Which rows are usable, what is wrong with a field,
  how many rows the options need: `SurveyFormTest.kt` checks all of it on the
  computer's JVM in a second, like `core`.
- **Nothing gets out of step.** There is one copy of the data, so the table,
  the warnings and the Result tab cannot disagree.

**Fields hold text, not numbers.** If the depth field held a `Double`,
typing `-0.` on the way to `-0.5` would be impossible, because `-0.` is not a
number yet. Keeping the text exactly as typed, and checking it with core's
`parseDecimal` (the same rule as for CSV files), avoids that. A field that is
not a valid number turns red and says why ("Not a number", "Must be at
least 1 m").

## Surviving the background: `rememberSaveable`

A phone app is often interrupted. When the phone turns, Android recreates the
screen. When memory is low, it may **kill the app's process** while you are in
another app, and restart it when you come back. Typed rows must survive both.

```kotlin
var form by rememberSaveable(stateSaver = SurveyFormSaver) { mutableStateOf(SurveyForm.example()) }
```

- `mutableStateOf` makes Compose redraw when `form` is given a new value.
- `remember` would keep it across redraws, but not when Android recreates the
  screen.
- `rememberSaveable` also writes it into the *saved instance state*, which
  Android keeps while the app is away. Only simple types can be saved there,
  so `SurveyFormSaver` converts the form to a list of strings
  (`toStrings()`) and back (`fromStrings()`). A unit test checks that a form
  comes back unchanged, even with odd text in it.

This was checked on the emulator. After editing a range, the app was sent to
the background and its process killed with `adb shell am kill` (Android does
this itself when memory runs low). On reopening, the app started *cold*
(a new process) and the edited value was still there.

## Opening a file: the system file picker

The app does not browse the phone's storage itself, and asks for **no
storage permission**. **Open CSV** starts Android's own file picker:

```kotlin
val openCsv = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
    if (uri != null) form = form.withFile(openSurveyFile(resolver, uri))
}
...
onOpenCsv = { openCsv.launch(CSV_TYPES) }
```

The user picks a file in the picker (from the phone, an SD card, a USB
stick, or a cloud drive if one is set up). The app receives a `Uri`, an
address like `content://…/document/123`, with permission to read **that one
file** only. `openSurveyFile` asks for the file's name, reads at most 5 MB,
and hands the text to `readSurveyCsv` (chapter 15). Every problem comes back
as a message on the Survey tab, never as a crash.

CSV files are labelled inconsistently: `text/csv`,
`text/comma-separated-values`, Excel's type, or nothing useful at all after
a download. So the picker is told to offer text files and those types
generously (`CSV_TYPES`). A file that is not a survey simply gets "The CSV
file must contain the columns: …".

## Fitting a phone screen

- **One line per ship:** three narrow fields and a delete button. A label
  inside each field did not fit: in an empty field the label is drawn large,
  and "Range (km)" wrapped onto two lines. So the column names are written
  once above the table. Each field gets a spoken name for screen readers
  instead ("Row 2, latitude"), using `semantics { contentDescription = … }`.
- **The keyboard:** number fields ask for the decimal keypad
  (`KeyboardType.Decimal`). The emulator's keyboard (Gboard) has a minus key
  there. Some phone makers' keyboards leave it out, which would make western
  longitudes impossible to type in decimal degrees; the **Degrees and
  minutes** format (chapter 20) uses an E/W toggle instead.
- **The keyboard does not hide the field:** `imePadding()` shrinks the
  scrolling area by the keyboard's height, so the field being typed in
  scrolls into view.
- **Switches:** the whole line (label, help, switch) can be tapped, and is
  read out as one switch (`Modifier.toggleable(role = Role.Switch)`).

## Testing

```bash
./gradlew :app:testDebugUnitTest     # SurveyFormTest, on the computer
./gradlew build                      # everything, with Lint
./gradlew installDebug               # then try it on the emulator
```

The app module's unit tests run on the JVM like core's. `app/build.gradle.kts`
switches them to JUnit 6 with `unitTests.all { it.useJUnitPlatform() }`.
The screen itself was checked by hand on the emulator: the layout, typing,
the warnings, the file picker, and the restart after being killed.
Automated screen tests (Compose UI tests on an emulator) may come with CI in
step 3g.

## Try it yourself

1. Run the app and turn on **Fit the depth from the ranges**. The example
   has three rows, so a warning asks for a fourth. Add one and type a
   position and range. When does the "These rows are left out" box appear
   and disappear?
2. In `MainActivity.kt`, change `rememberSaveable(stateSaver = SurveyFormSaver)`
   to `remember`. Edit a row, then turn the emulator (the rotate buttons in
   its toolbar). What happens to your edit? Undo the change.
3. In `SurveyForm.toStrings()`, leave out the notices (as a mutation check
   did). Which test fails, and what would a user have seen?
