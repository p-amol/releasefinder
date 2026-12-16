# 17. The Result tab

The phone app now locates the release. The **Result** tab shows the
position, depth and RMS misfit, the error ellipse, the geometry warnings,
the advice for the next survey, and how well each ship's range fits. The
texts are the Streamlit app's (`show_results` in `app.py`), and for the
example survey every number is the same. This chapter assumes chapters 6
(the error ellipse), 7 (warnings), 9 (the Streamlit app) and 16 (the Survey
tab).

| File | Does |
|---|---|
| `core/…/Advice.kt` | `radiusAdvice`, `formatLat`/`formatLon`: ported from `app.py`, with its tests |
| `app/…/ResultReport.kt` | `SurveyForm.locate()`: the result as texts and a table. Plain Kotlin, unit-tested |
| `app/…/ResultScreen.kt` | Draws it |
| `app/…/SurveyGuidance.kt` | The six survey tips, at the top of the Survey tab |

## Always the current survey

In Streamlit you press **Calculate** and the result stays on the page until
the next press. On the phone, the Result tab always shows the fix for the
survey **as it is now** on the Survey tab:

```kotlin
val outcome = remember(form) { form.locate() }
```

`remember(form) { … }` runs the block once, keeps its result, and runs it
again only when `form` changes. Solving takes a few milliseconds, so there is
no need for a separate "calculate" step, and two problems disappear:

- the tab can never show a fix for data that has been edited since;
- nothing extra has to be saved when Android closes the app (chapter 16): the
  form is saved, and the result is worked out from it again.

The **Locate** button at the bottom of the Survey tab only switches to the
Result tab. It is there because people look for a button.

## Three outcomes

`form.locate()` returns one of three things, a *sealed interface*:

```kotlin
sealed interface Outcome {
    data class NotReady(val reasons: List<String>) : Outcome
    data class Failed(val message: String) : Outcome
    class Located(val report: ResultReport) : Outcome
}
```

*Sealed* means these are all the kinds there are. So when the screen does
`when (outcome) { is NotReady -> …; is Failed -> …; is Located -> … }`, the
compiler checks that every case is handled. Python would use `None`, an
exception, or a tuple for the same thing; Kotlin makes the three cases
explicit.

- **NotReady** lists what to fix ("At least 4 complete rows are needed…",
  "Release depth: Required"), so an incomplete survey gives a useful page,
  not an error.
- **Failed** carries the solver's message if `locate` refuses the input.
- **Located** carries a `ResultReport`: every text and table cell the tab
  shows, already formatted.

## Texts worked out away from the screen

As with the Survey tab, the screen only draws. `ResultReport.kt` works out
the content and has no Android in it, so `ResultReportTest.kt` checks it on
the computer. The main test runs the example survey and compares with the
Python app's output, word for word:

| | Python (Streamlit) and Kotlin |
|---|---|
| position | 0.003617°N, 77.362780°E |
| RMS misfit | 12.6 m |
| ellipse | 63 m by 44 m, long axis towards 93° |
| advice | "typically 0.4 times the depth … about 2.6 times as far" |
| misfits | −9.7, −10.5, −16.4 m |
| anchor | 359 m (`testdata`: 358.6 m) |

Numbers are formatted with core's `fixed()` and `general()`, which always use
a decimal point, whatever the phone's language (chapter 14).

## The advice, ported to core

`radiusAdvice` warns when the ships stayed close to the release. It uses
the *median* ship distance, so one deliberate range from overhead does not
set it off. It is maths, not screen code, so it lives in `core` with its
Python tests. A mutation check shows why the median matters: with the
*mean* instead, the test "one range from overhead does not set off the
advice" fails.

## Small screen details

- **Cards for the main values**, two per line, like Streamlit's
  `st.metric`.
- **The position can be copied.** The cards sit in a `SelectionContainer`:
  long-press to select the latitude and longitude, then copy them into a
  message.
- **The ship table** reads, for a screen reader, one row at a time
  ("1, 5.139, 5.149, −9.7"), thanks to `semantics(mergeDescendants = true)`.
- **The survey guidance** has its own Guide tab (`SurveyGuidance.kt`): two
  pictures and the rules for taking good ranges. The advice refers to it. The
  pictures are in `res/drawable-nodpi`, which tells Android not to scale them
  for the screen's density; `Image` fits them to the screen's width. The tab
  ends with a short privacy statement. Google Play requires one inside the
  app as well as on a web page; the full text is `PRIVACY.md`.

## Try it yourself

1. On the Survey tab, set **Typical range error** to 2 and open the Result
   tab. The ellipse shrinks from 63 m by 44 m to 25 m by 18 m. Why exactly
   in proportion? (Chapter 6: the covariance is multiplied by σ².)
2. Clear the depth field and open the Result tab. What does it say? Where in
   `ResultReport.kt` does that text come from?
3. In `ResultScreen.kt`, replace `remember(form) { form.locate() }` with just
   `form.locate()`. The app still works. What changed, and when would it
   matter? (Hint: how often does Compose redraw while you scroll?)
