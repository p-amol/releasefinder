# 19. Saving and sharing the results

The end of the Result tab has two buttons. They write the same CSV file as
the Streamlit app's **Download results as CSV**:

- **Save CSV** puts it in a file you choose, for example in Downloads. It
  works offline and needs no permission.
- **Share CSV** opens Android's Share sheet with the file attached, for
  e-mail, a messenger, Drive or Quick Share. The message text is a one-line
  summary ("Release position 0.003617°N 77.362780°E, depth (given) 4744 m,
  RMS misfit 12.6 m."), so even an app that ignores attachments passes the
  position on.

This chapter assumes chapters 15 to 17.

| File | Does |
|---|---|
| `core/…/Export.kt` | `exportCsv`: ports `export_table` from `app.py`, with the same columns |
| `app/…/ResultFiles.kt` | `saveText` and `shareCsv`: the Android side |
| `app/src/main/res/xml/file_paths.xml` and the `<provider>` in the manifest | Which file other apps may read |

## The file: same as the Streamlit app's

One header line and one line of values: latitude, longitude, depth, whether
the depth was fitted, the sound-speed factor, RMS misfit, the range error
assumed, the 95% ellipse and the warning codes. `ExportTest` compares it with
the Python app's own export of the example survey. The header must match
exactly, and the numbers to 10⁻⁶.

Two details make the files alike:

- **Plain decimals.** Python writes `0.0003617`. Kotlin's `toString()` would
  write `3.617E-4`, which spreadsheets read, but people do not. `number()`
  goes through `BigDecimal(...).toPlainString()`. A test with a fix near the
  equator fails if it uses `toString()` instead.
- **`True` and `False`** in the "Depth fitted" column, as pandas writes
  Python's booleans, not Kotlin's `true`/`false`.

## Saving: the picker again, the other way round

Opening a file (chapter 16) used `OpenDocument`; saving uses
`CreateDocument("text/csv")`:

```kotlin
val save = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("text/csv")) { uri ->
    if (uri != null) status = saveText(context.contentResolver, uri, csv) ...
}
...
save.launch(EXPORT_FILE_NAME)          // suggests "release_position.csv"
```

Android's picker lets the user choose the folder and the name, then hands the
app a `content://` address. The app may write **that one file** only. As with
opening, the app needs no storage permission. `openOutputStream(uri, "wt")`
opens it for writing (`w`) and empties a file that already existed (`t`,
truncate).

One Compose detail: the callback runs *later*, when the user comes back
from the picker. `rememberUpdatedState(report.csv)` makes sure it writes the
CSV for the result shown *then*, not the one from when the button was first
drawn.

## Sharing: why a FileProvider

Every Android app has its own private folders, and other apps cannot read
them. That is good for privacy, but it means the app cannot hand Gmail a
plain file path. Instead:

1. `shareCsv` writes the CSV into the app's **cache** folder
   (`cache/exports/release_position.csv`).
2. A **FileProvider**, declared in the manifest, turns that file into a
   `content://io.github.pamol.releasefinder.files/exports/release_position.csv`
   address. `res/xml/file_paths.xml` lists the only folder it may hand out:
   `exports/` in the cache.
3. The share `Intent` carries the address with
   `FLAG_GRANT_READ_URI_PERMISSION`. The app the user picks may read that
   file, and only that file, only for this share.

The provider is `exported="false"`: no other app can open it on its own,
only through an address this app hands over. `FileProvider` comes from the
`androidx.core` library. The app already got it indirectly through
`activity-compose`, but since the code now uses it directly, it is named in
the version catalogue (1.19.1, the newest stable).

## Checked on the emulator

- **Save CSV:** the picker opened in Downloads with `release_position.csv`
  suggested. After saving, "Saved the results." appeared, and the file read
  back with `adb` matched the Python app's export.
- **Share CSV:** the Share sheet showed "Sharing 1 file:
  release_position.csv" and offered Gmail, Drive and Quick Share. Nothing
  was sent; the test file was deleted afterwards.

## Try it yourself

1. Save the CSV, then try to open it with **Open CSV** on the Survey tab.
   What does the app say, and why? (Hint: compare the export's columns with
   a survey file's, chapter 15.) The two kinds of file are different on
   purpose.
2. In `Export.kt`, change the last line of `number()` to `x.toString()` and
   run `./gradlew :core:test`. Which test fails, and what did the value look
   like? Undo the change.
3. In `file_paths.xml`, change `path="exports/"` to `path="other/"` and run
   the app. What happens when you press Share CSV? (The app stops:
   `FileProvider` refuses to give out an address for a file outside the
   folders listed, "Failed to find configured root that contains
   …/cache/exports/release_position.csv". `adb logcat -b crash` shows it.)
   Undo the change.
