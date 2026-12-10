/*
 * Opening a survey CSV file that the user picked with Android's system file
 * picker. The picker hands the app a content:// address (a Uri) for that one
 * file, and permission to read it: the app needs no storage permission. The
 * reading and checking itself is core's readSurveyCsv. See chapter 16.
 */
package io.github.pamol.releasefinder

import android.content.ContentResolver
import android.net.Uri
import android.provider.OpenableColumns
import io.github.pamol.releasefinder.core.SurveyFile
import io.github.pamol.releasefinder.core.readSurveyCsv
import java.io.IOException
import java.io.InputStream

/**
 * File types the picker offers. CSV files are labelled inconsistently
 * (text/csv, text/comma-separated-values, Excel's type, or no useful type at
 * all when downloaded), so the list is generous; a file that is not a
 * survey gets a clear message from readSurveyCsv.
 */
val CSV_TYPES = arrayOf("text/*", "application/csv", "application/vnd.ms-excel", "application/octet-stream")

/** A survey of thousands of pings is well under this; anything larger is not one. */
const val MAX_FILE_BYTES = 5_000_000

/** Read and check the survey file at [uri]. Problems come back as messages, never as a crash. */
fun openSurveyFile(resolver: ContentResolver, uri: Uri): SurveyFile {
    val name = displayName(resolver, uri) ?: "the file"
    return try {
        val bytes = resolver.openInputStream(uri)?.use { readAtMost(it, MAX_FILE_BYTES + 1) }
            ?: return SurveyFile(null, errors = listOf("Cannot open $name."))
        if (bytes.size > MAX_FILE_BYTES) {
            return SurveyFile(null, errors = listOf("$name is too large for a survey file (over 5 MB)."))
        }
        readSurveyCsv(bytes.decodeToString(), name)
    } catch (e: IOException) {
        SurveyFile(null, errors = listOf("Cannot open $name: ${e.message}"))
    } catch (e: SecurityException) {
        SurveyFile(null, errors = listOf("Cannot open $name: ${e.message}"))
    }
}

/** The file's name as the user saw it in the picker, e.g. "survey.csv". */
private fun displayName(resolver: ContentResolver, uri: Uri): String? =
    resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
        if (cursor.moveToFirst()) cursor.getString(0) else null
    }

/** Up to [limit] bytes from [stream]. (InputStream.readNBytes needs Android 13.) */
private fun readAtMost(stream: InputStream, limit: Int): ByteArray {
    val buffer = java.io.ByteArrayOutputStream()
    val chunk = ByteArray(64 * 1024)
    while (buffer.size() < limit) {
        val n = stream.read(chunk, 0, minOf(chunk.size, limit - buffer.size()))
        if (n < 0) break
        buffer.write(chunk, 0, n)
    }
    return buffer.toByteArray()
}
