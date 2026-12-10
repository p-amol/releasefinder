/*
 * Saving and sharing the results CSV (core's exportCsv). Saving writes to
 * a file the user chose in Android's "save as" picker; sharing hands a copy
 * to another app (e-mail, a messenger) through the Share sheet. Neither
 * needs a permission. See chapter 19 of the guide.
 */
package io.github.pamol.releasefinder

import android.content.ClipData
import android.content.ContentResolver
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.core.content.FileProvider
import io.github.pamol.releasefinder.core.EXPORT_FILE_NAME
import java.io.File
import java.io.IOException

/** Write [text] to the file the user picked. Returns an error message, or null if it worked. */
fun saveText(resolver: ContentResolver, uri: Uri, text: String): String? = try {
    // "wt": write, and truncate a file that already existed.
    val stream = resolver.openOutputStream(uri, "wt") ?: return "Could not open the file."
    stream.use { it.write(text.toByteArray()) }
    null
} catch (e: IOException) {
    "Could not save: ${e.message}"
} catch (e: SecurityException) {
    "Could not save: ${e.message}"
}

/**
 * Open the Share sheet with the CSV as an attachment and [summary] as the
 * message text.
 *
 * Another app cannot read this app's files directly. The CSV is written to
 * the app's cache folder, and a FileProvider (declared in the manifest)
 * gives it a content:// address that the receiving app may read, only that
 * file, only for this share.
 */
fun shareCsv(context: Context, csv: String, summary: String) {
    val folder = File(context.cacheDir, "exports").apply { mkdirs() }
    val file = File(folder, EXPORT_FILE_NAME).apply { writeText(csv) }
    val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", file)
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/csv"
        putExtra(Intent.EXTRA_STREAM, uri)
        putExtra(Intent.EXTRA_SUBJECT, "Release position")
        putExtra(Intent.EXTRA_TEXT, summary)
        // Lets the chosen app read the file (and the chooser show a preview).
        clipData = ClipData.newRawUri(EXPORT_FILE_NAME, uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    context.startActivity(Intent.createChooser(send, "Share results"))
}
