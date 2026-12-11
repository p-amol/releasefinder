# 15. Reading survey files in Kotlin

The phone app has to read the same CSV files as the Streamlit app (chapter 9),
and say the same things about rows it cannot use. This chapter covers
`android/core/src/main/kotlin/io/github/pamol/releasefinder/core/SurveyCsv.kt`,
the port of the table code in `app.py`. It assumes chapters 9 and 13.

Like the solver, it lives in `core`: plain Kotlin, no Android, tested on
the computer in seconds. The screens (next step) will only call it.

## What is ported

| Python (`app.py`) | Kotlin (`SurveyCsv.kt`) | Does |
|---|---|---|
| `COLUMNS`, `LIMITS`, … | the same names | The three columns, the valid ranges |
| `check_rows(df)` | `checkRows(rows)` | Usable rows, and a reason for each other row |
| `describe_problems(...)` | `describeProblems(...)` | At most 10 problems as list lines |
| `read_survey_csv(file)` | `readSurveyCsv(text, name)` | A whole file: columns, problems, line numbers |
| `depth_from_old_column(df)` | `depthFromOldColumn(rows)` | The depth from an old file's per-row depth |
| `load_example_data()` | `loadExampleData()` | The three-ship example survey |

The messages are the Python ones, word for word ("Latitude 95 is outside -90
to 90", "4 of 5 rows in survey.csv were skipped"), and the Python tests are
ported under the same names.

**Messages instead of `st.warning`.** The Python function shows its warnings
and errors itself, with `st.warning` and `st.error`. Kotlin's `core` has no
screen, so `readSurveyCsv` returns them in a `SurveyFile` object (`stations`,
`warnings`, `errors`, `oldDepthM`), and the screen will show them. This also
makes the tests simpler: Python's tests have to replace `st.warning` with a
stand-in to see what was shown; Kotlin's just look at the result.

## A table without pandas

In Python a table is a pandas `DataFrame`. Kotlin has no such thing built in,
and `core` takes no libraries, so a table is a list of rows, each row a
`Map<String, String>`: column name to the text in that cell.

```kotlin
mapOf("Latitude" to "0.01", "Longitude" to "77.36", "Distance (km)" to "4.76")
```

`checkRows` turns the text into numbers itself and keeps each usable row
with its index in the table, as an `IndexedValue<Station>` (a pair of
`index` and `value` from Kotlin's standard library). Python keeps the
`DataFrame`'s row labels for the same reason: so a problem can be reported
as "Line 5" or "Row 3", whichever the caller needs. That choice is passed in
as a function:

```kotlin
describeProblems(checked.problems) { "Line ${data[it].line}" }
```

The `{ ... }` after the call is a *lambda*, a small function written in
place, like Python's `lambda i: f"Line {i + 2}"`. When a function's last
parameter is a function, Kotlin lets the lambda go outside the brackets;
`it` is the name of its one parameter.

## The CSV reader

pandas reads CSV in Python. Kotlin's `parseCsv` does it in about 50 lines,
following the CSV standard (RFC 4180):

- fields are separated by commas, records by line breaks;
- a field in double quotes may contain commas and line breaks, and `""` for
  one quote: `"say ""hi"""` is `say "hi"`;
- Windows line ends (`\r\n`) work, and so does the invisible *byte-order
  mark* that Excel writes at the start of a UTF-8 file.

It reads one character at a time and remembers one thing, whether it is
inside quotes. A comma or line break ends a field only outside quotes. Code
that works like this, where what a character means depends on a remembered
state, is called a *state machine*.

Each record remembers the line it starts on, so a problem is reported with
the line number a text editor shows, even after a quoted field that spans
two lines. (Python computes the line as the row number plus 2, which is right
unless a field spans lines.)

## Small differences, on purpose

Where pandas would do something unhelpful, the Kotlin is a little stricter
or a little friendlier. The tests marked "Kotlin only" pin each one down.

- **Numbers must look like numbers.** `parseDecimal` accepts what people
  write (`4.76`, `-0.5`, `.5`, `1e3`) and nothing else. Kotlin's own
  `toDouble()` would also accept `NaN`, `Infinity`, hexadecimal `0x1p3` and
  Java's `1d`. pandas accepts `inf`, so **the Python app kept a row with a
  slant range of `inf`** (it is positive), and the solver then failed. In
  Kotlin that row is skipped: "Distance (km) 'inf' is not a number". Porting
  found the bug; pull request #25 fixed the Python to give the same message.
- **Spaces around headers and numbers are ignored** (` Latitude `, ` 0.01 `),
  as spreadsheets sometimes write them.
- **A row with more fields than the header** makes pandas refuse the whole
  file with a cryptic message; Kotlin refuses it too, but says which line.
- **An unclosed quote** ("the quoted field starting on line 2 is never
  closed") is reported the same way.

## Positions in degrees and minutes

Chapter 9 explains the rule: a space separates degrees from minutes
(`12 34.567`), no space means decimal degrees, and a minus means south or
west. `parseCoordinate` is the port of Python's `parse_coordinate`, with the
same two regular expressions and the same messages. Two Kotlin points:

- **A result with a reason.** Python returns a tuple `(value, reason)`.
  Kotlin returns a small `data class Coordinate(val value: Double?, val
  reason: String?)`, and the caller checks `coordinate.value == null`.
  `match.destructured` names the regular expression's three groups at once:
  `val (sign, degrees, minutesText) = match.destructured`.
- **The sign of −0, again.** In Kotlin, `"-0".toDouble()` *is* `-0.0`, a
  negative zero that keeps its sign, but `"-0".toInt()` is plain `0`. So
  whether "take the sign from the degrees" goes wrong depends on how the
  degrees are parsed. The code avoids the question by keeping the sign
  apart from the start. The mutation check uses `toInt()`, and fails the
  same three tests as in Python, including the shared file
  `testdata/example_equator_degmin.csv`.

`readSurveyCsv` now also returns the usable rows' text (`SurveyFile.texts`),
so the phone shows a file's positions as written, and `formatLatDm` writes
`0°00.2170'N` for the Result tab, rounding like Python's `round()` (through
`BigDecimal`, the double's exact value).

**Typing them on a phone.** The cells ask for the number keypad
(`KeyboardType.Decimal`). On the emulator's Gboard that keypad has a minus
and a space key, and tapping them really types `-0 00.52026` into a cell.
This was checked by tapping the on-screen keys. `adb shell input text`
would not do: it skips the keyboard, so it cannot show whether the keypad
lets a space through. Other makers' keyboards may lack the space key on
their number keypad; the **Degrees and minutes** format (chapter 20) types
degrees and minutes in separate fields, so it needs neither space nor
minus.

## Testing it

`SurveyCsvTest.kt` holds the ported Python tests (the messy file with one
problem of each kind, the cut-short problem list, missing columns, no usable
rows, the old depth column) and the Kotlin-only ones above. One test checks
that `loadExampleData()` is exactly the survey in
`testdata/example_equator.json`, so the app's example and the shared test
case cannot drift apart.

A mutation check: removing the line that skips blank rows makes the two
"messy file" tests fail, because the blank line 4 is then reported as a row
with three empty cells.

## Try it yourself

1. Add a test that reads a file with a semicolon as separator (as some
   European spreadsheets write: `Latitude;Longitude;Distance (km)`). What
   does `readSurveyCsv` say? Is that message good enough for a user at sea?
2. In `parseCsv`, delete the `'\r' -> {}` branch and run the tests. They
   still pass. Why? (Hint: look at what `checkRows` and the header code do
   with spaces.) Undo the change.
3. Python's `general()` equivalent is `f"{value:g}"`. What does Kotlin's
   `general()` give for `1e-5`, and what does Python give? Does it matter for
   these messages?
