# 20. Choosing the position format

Both apps have a **Positions in** switch: *Decimal degrees* or *Degrees and
minutes*. In degrees and minutes every position is typed in three parts:
whole degrees, minutes, and a hemisphere (N or S, E or W). This chapter
explains why the switch exists, the rules the two apps share, how
converting works and where it rounds, and how each app keeps its screen in
step.

This chapter assumes chapters 9, 15 and 16.

| File | Does |
|---|---|
| `python/src/releasefinder/app.py` | The shared rules (`DM_PARTS`, `check_rows`, `degrees_minutes_texts`, `decimal_text`, `position_format`), and the Streamlit switch |
| `android/core/…/SurveyCsv.kt` | The same rules, ported line by line |
| `android/app/…/SurveyForm.kt` | The form's `format`, `withFormat`, `withExample`, `cleared` |
| `android/app/…/SurveyScreen.kt` | The segmented button, the ship cards, the hemisphere toggle |

## Why a switch

Chapter 9 introduced one cell for both formats: `12 34.567` is degrees and
minutes, because a space separates them, and a minus sign means south or
west. That needs two keys on a phone's number keypad, space and minus. The
emulator's keyboard has both, but which keys a number keypad shows is up to
the keyboard app, and some leave one or both out. Without a minus key, half
the world cannot be typed.

The other characters a number keypad offers are all taken: `.` is the
decimal point, `-` the sign, and `,` the decimal point in many countries and
the column separator in CSV files. So instead of a separator character, the
degrees and minutes get **fields of their own**, and the sign gets a
**toggle**: nothing to type but digits and a point.

The toggle also settles a trap from chapter 9 for good. Half a degree south
used to be `-0 30`, and the sign had to be read from the text, because −0 as
a number is just 0. With a hemisphere toggle there is no minus sign at all:
0, 30 and S is −0.5.

Decimal degrees stay the default, and still take `12 34.567` in a cell (and
CSV files take both formats, as before), so nothing that worked stops
working.

## The shared rules

**A second table layout.** In degrees and minutes each position takes three
columns, listed in `DM_PARTS`:

| Position | Degrees | Minutes | Side | Letters |
|---|---|---|---|---|
| Latitude | `Lat deg` | `Lat min` | `N/S` | N, S |
| Longitude | `Lon deg` | `Lon min` | `E/W` | E, W |

`check_rows` sees which layout it has from the column names. For degrees
and minutes it reads a position with `join_degrees_minutes` (degrees must
be whole, minutes below 60, neither signed), and its messages still name
the position: "Latitude degrees '12.5' are not a whole number (write the
rest as minutes)". One subtlety: the side columns always hold a letter, so
a row with only its letters set counts as **blank**, not as a faulty row.

**Converting one position.** Two functions turn a position from one layout
into the other:

- `degrees_minutes_texts(text)` gives the degrees, minutes and side to show.
  Text already written as degrees and minutes (`12 34.567`) keeps its digits
  exactly. Decimal degrees are split (`split_degrees_minutes`) with the
  minutes rounded to **4 decimals**.
- `decimal_text(degrees, minutes, positive)` gives the decimal text, to
  **6 decimals** of a degree, without trailing zeros (`-0.5`, not
  `-0.500000`).

Text that is not a position is not thrown away: it is carried over (into the
degrees field, or as "12.5 30"), so the user still sees what they typed and
the row's message says what is wrong.

**The format a file opens in.** `position_format(texts)` says degrees and
minutes only if every position in the file is written that way; a file that
mixes the two opens in decimal degrees.

## Where converting rounds (a known issue)

Four decimals of a minute is 1/600 000 of a degree, about 0.2 m; six
decimals of a degree is about 0.1 m. Neither can hold every value of the
other exactly, so a round trip can move a position a little. Follow the
example's first latitude:

| Step | Value |
|---|---|
| Decimal degrees, as typed | −0.008671° |
| × 60 = minutes | 0.52026′ |
| rounded to 4 decimals | **0.5203′** S |
| ÷ 60 | 0.0086717° |
| rounded to 6 decimals | **−0.008672°** |

The last digit moved by one: 0.1 m. That is the whole of it, for two reasons:

- **The error is bounded.** Rounding minutes to 4 decimals moves a value by
  at most 0.00005′ = 0.00000083°, so the decimal degrees come back within
  one unit of the sixth decimal.
- **It happens only once.** After one switch each way, the decimal text has
  6 decimals that came from 4-decimal minutes. Rounding to 6 decimals moved
  it by at most half a unit, 0.0000005°, which is 0.0000005 × 60 = 0.00003′.
  That is less than half a unit of the fourth decimal of a minute
  (0.00005′), so rounding the minutes again gives back the same 4-decimal
  minutes, and from them the same decimal text. `test_switching_back_and_forth_settles_at_once` checks this
  on 10 000 random positions.

Positions typed in degrees and minutes are never changed: going to decimal
and back gives the same minutes. And a fix computed from converted positions
can move by about the same 0.1 m (the example's longitude 77.362780°E
becomes 77.362781°E); ranges are rarely better than a few metres.

Keeping the exact text would mean remembering the old text of every field
until it is edited, in both apps, for 0.1 m. That was judged not worth it;
the README lists it under **Known issues**.

## The Streamlit app: a table that can be replaced

Streamlit runs the whole script on every click, and `st.data_editor` keeps
the user's edits *relative to the table it was given*. Switching the format
gives it a table with different columns, so the edits must be applied first
and then the editor must start again from the result. The app does this
with three entries in `st.session_state`:

| Key | Holds |
|---|---|
| `table` | The table the editor starts from, in the current format |
| `edited-table` | The editor's result on the last run, edits included |
| `table-version` | Part of the editor's `key`; a new number means a new editor |

The switch is `st.segmented_control(..., required=True, on_change=_switch_format)`.
`required=True` means one option is always chosen; clicking the chosen one
does nothing. The **callback** runs before the script, so it can convert
`edited-table` into the new format, store it as `table`, and bump the
version. The editor then appears with a new key, starting from the converted
table.

Never feed the editor's result back in as its own input
(`st.session_state.table = st.data_editor(st.session_state.table)`): each
run would then reapply the edits to a table that already has them, and
every other edit disappears. Here the result goes to `edited-table` and
only the callback (or new data) changes `table`.

**Why the switch is under the file upload.** A loaded file sets the format.
Streamlit allows setting a widget's value through `st.session_state` only
*before* the widget is drawn in that run, so the code that reads the file
must run first, and the switch is drawn after it.

**The hemisphere columns** are `SelectboxColumn`s with only the two letters
as options and `required=True`, so a cell cannot be left empty. Their
`default` is the last row's letter: a survey in the south gets S in every
new row without choosing it each time.

The anchor-drop position follows the switch too: `_anchor_to_format`
converts its fields (keys `anchor-Latitude`, or `anchor-Latitude-deg`,
`-min` and `-side`) in the same callback.

## The Android app: the form converts itself

On Android the screen keeps no state (chapter 16): `SurveyForm` does, and the
screen draws it. So the work is in the form:

- Each `RowText` keeps its decimal text (`lat`, `lon`) and also a `DmText`
  for each position (`latDm`, `lonDm`: degrees, minutes, `positive`). Only
  the fields of the current `format` are read.
- `withFormat(newFormat)` converts every row and the anchor with the core
  functions above.
- `withFile` picks the format from the file's positions.
- `withNewRow` copies the last row's hemispheres, like the Streamlit
  column default.
- `withExample` and `cleared` replace what the buttons used to do inline.
  The old **Example** button copied the example's rows straight in, so in
  degrees and minutes the new fields would have stayed empty. Going through
  `withFormat` fixes that, and `exampleAndClearKeepTheFormat` tests it.

`toStrings` saves the format and the new fields too, so they survive the
system stopping the app in the background.

**The screen.** The switch is Material 3's `SingleChoiceSegmentedButtonRow`.
In degrees and minutes each ship is a two-line card:

```
1  [ 12 ]° [ 34.567 ]' (N)   [ 5.139 ]     latitude, slant range
   [ 77 ]° [ 22.559 ]' (E)       ✕         longitude, delete
```

**Fitting a 360 dp screen.** A typical phone is about 360 dp wide, 328 dp
inside the margins. A two-segment N|S control needs about 88 dp; with it the
minutes field would be too narrow for `34.567`. So the hemisphere is **one
48 dp button** (the smallest comfortable touch target) that shows the
current letter and flips it when tapped. For screen readers it has a name
and a state, "Row 1, latitude hemisphere, north", set with
`semantics { contentDescription = …; stateDescription = … }`.

The degrees fields ask for `KeyboardType.Number` (whole numbers); minutes
and the range for `KeyboardType.Decimal`.

## Testing it

- `test_app.py` / `SurveyCsvTest.kt`: the conversion functions, the second
  layout in `check_rows`, the format of a file, and the round trip settling
  (the same tests in both languages, under the same names).
- `test_app.py` also drives the real Streamlit script with `AppTest`:
  switching gives the example's fix within 0.2 m, and the anchor fields
  convert both ways.
- `SurveyFormTest.kt`: switching converts rows and anchor, a file sets the
  format, new rows keep the hemispheres, Example and Clear keep the format,
  and the saved form comes back the same.
- The phone screen was checked on the emulator: switching, toggling, adding
  a row, Example, Locate and the anchor fields.

## Try it yourself

From `python/`:

```bash
.venv/bin/python -c "
from releasefinder.app import degrees_minutes_texts, decimal_text
once = decimal_text(*degrees_minutes_texts('-0.008671'))
print(once, decimal_text(*degrees_minutes_texts(once)))
print(degrees_minutes_texts('-0 30'), decimal_text('0', '30', False))
"
```

The first line shows the one-digit change and that it then stays put; the
second that half a degree south needs no minus sign.
