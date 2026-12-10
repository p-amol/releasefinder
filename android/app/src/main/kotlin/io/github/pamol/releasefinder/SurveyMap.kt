/*
 * The survey map on the Result tab, drawn with Compose's Canvas: no map
 * library and nothing downloaded, so it works offline. The numbers come from
 * core's SurveyMapData (MapGeometry.kt); this file only turns metres into
 * pixels and draws. The colours are the Streamlit map's (plot.py). See
 * chapter 18 of the guide.
 */
package io.github.pamol.releasefinder

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import io.github.pamol.releasefinder.core.MapPoint
import io.github.pamol.releasefinder.core.SurveyMapData
import io.github.pamol.releasefinder.core.fixed
import io.github.pamol.releasefinder.core.formatLat
import io.github.pamol.releasefinder.core.formatLon
import io.github.pamol.releasefinder.core.general
import kotlin.math.hypot

// The Streamlit map's colour-blind-safe colours, and neutral inks.
private val BLUE = Color(0xFF257DE0)
private val ORANGE = Color(0xFFF47230)
private val AQUA = Color(0xFF00B894)
private val TEXT = Color(0xFF191919)
private val MUTED = Color(0xFF666666)
private val GRID = Color(0xFFE4E4E4)

/** The map, then a legend and the error-ellipse inset below it. */
@Composable
fun SurveyMap(map: SurveyMapData, fixLat: Double, fixLon: Double, rangeSigmaM: Double) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        MapCanvas(
            map,
            Modifier
                .fillMaxWidth()
                .aspectRatio(1f)
                .semantics {
                    contentDescription = "Map: the range circles of ${map.ships.size} ship positions " +
                        "cross at the fix, ${formatLat(fixLat)} ${formatLon(fixLon)}."
                },
        )
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Legend(map, Modifier.weight(1f))
            EllipseInset(map, rangeSigmaM)
        }
    }
}

/** Ships, range circles, the fix and the rest, on a grid of round degrees. */
@Composable
private fun MapCanvas(map: SurveyMapData, modifier: Modifier) {
    val measurer = rememberTextMeasurer()
    val labelStyle = MaterialTheme.typography.labelSmall.copy(color = MUTED)
    val numberStyle = MaterialTheme.typography.labelMedium.copy(color = TEXT)
    Canvas(modifier) {
        drawRect(Color.White)
        // Metres to pixels: the square centre ± halfSize fills the canvas.
        val scale = size.width / (2 * map.halfSizeM)
        fun at(p: MapPoint) = Offset(
            ((p.east - (map.centre.east - map.halfSizeM)) * scale).toFloat(),
            (((map.centre.north + map.halfSizeM) - p.north) * scale).toFloat(), // north is up
        )
        val fix = at(MapPoint(0.0, 0.0))
        clipRect {
            for (t in map.eastTicks) {
                val x = at(MapPoint(t.positionM, 0.0)).x
                drawLine(GRID, Offset(x, 0f), Offset(x, size.height), strokeWidth = 1.dp.toPx())
            }
            for (t in map.northTicks) {
                val y = at(MapPoint(0.0, t.positionM)).y
                drawLine(GRID, Offset(0f, y), Offset(size.width, y), strokeWidth = 1.dp.toPx())
            }
            map.ships.zip(map.radiiM).forEach { (ship, radius) ->
                if (radius != null) {
                    drawCircle(BLUE.copy(alpha = 0.6f), (radius * scale).toFloat(), at(ship), style = Stroke(1.dp.toPx()))
                }
            }
            map.anchor?.let { anchor ->
                val a = at(anchor)
                drawLine(
                    MUTED, fix, a, strokeWidth = 1.dp.toPx(),
                    pathEffect = PathEffect.dashPathEffect(floatArrayOf(6.dp.toPx(), 4.dp.toPx())),
                )
                label(measurer, "${fixed(hypot(anchor.east, anchor.north), 0)} m", (fix + a) / 2f, labelStyle)
                triangle(a, up = true, AQUA)
            }
            map.ships.forEachIndexed { i, ship ->
                val p = at(ship)
                triangle(p, up = false, TEXT)
                label(measurer, "${i + 1}", p + Offset(6.dp.toPx(), -18.dp.toPx()), numberStyle)
            }
            map.alternative?.let { square(at(it), BLUE, filled = false) }
            square(fix, ORANGE, filled = true)
        }
        // Degree labels along the bottom and left edges, inside the map. A
        // label that would run off the right edge is left out rather than
        // moved away from its grid line.
        for (t in map.eastTicks) {
            val x = at(MapPoint(t.positionM, 0.0)).x + 2.dp.toPx()
            if (x + measurer.measure(t.label, labelStyle).size.width <= size.width) {
                label(measurer, t.label, Offset(x, size.height - 14.dp.toPx()), labelStyle)
            }
        }
        for (t in map.northTicks) {
            label(measurer, t.label, Offset(2.dp.toPx(), at(MapPoint(0.0, t.positionM)).y - 14.dp.toPx()), labelStyle)
        }
    }
}

/** What the symbols mean; only those on this map. */
@Composable
private fun Legend(map: SurveyMapData, modifier: Modifier) {
    val items = buildList {
        add(TEXT to "▼  ships (numbered)")
        add(BLUE to "○  range circles")
        add(ORANGE to "■  fix")
        if (map.alternative != null) add(BLUE to "□  mirror-image fit")
        if (map.anchor != null) add(AQUA to "▲  anchor drop")
    }
    Column(modifier) {
        items.forEach { (color, text) ->
            Text(
                buildAnnotatedString {
                    withStyle(SpanStyle(color = color)) { append(text.take(1)) }
                    append(text.drop(1))
                },
                style = MaterialTheme.typography.bodySmall,
            )
        }
    }
}

/** The 95% error ellipse, enlarged: it is far smaller than the survey. */
@Composable
private fun EllipseInset(map: SurveyMapData, rangeSigmaM: Double) {
    val ellipse = map.ellipse
    Column(horizontalAlignment = androidx.compose.ui.Alignment.CenterHorizontally) {
        Text(
            if (ellipse == null) {
                "Position not determined"
            } else {
                "95% ellipse (${general(rangeSigmaM)} m ranges)\n" +
                    "${fixed(2 * ellipse.semiMajorM, 0)} m by ${fixed(2 * ellipse.semiMinorM, 0)} m"
            },
            style = MaterialTheme.typography.labelSmall,
        )
        val sizeM = (ellipse?.semiMajorM ?: 5.0) * 1.4 // the inset shows ± this
        val measurer = rememberTextMeasurer()
        val labelStyle = MaterialTheme.typography.labelSmall.copy(color = MUTED)
        Canvas(
            Modifier
                .size(140.dp)
                .semantics {
                    contentDescription = if (ellipse == null) {
                        "The position is not determined in every direction."
                    } else {
                        "95% error ellipse, ${fixed(2 * ellipse.semiMajorM, 0)} by " +
                            "${fixed(2 * ellipse.semiMinorM, 0)} metres, long axis towards " +
                            "${fixed(ellipse.azimuthDeg, 0)} degrees."
                    }
                },
        ) {
            drawRect(Color.White)
            val scale = size.width / (2 * sizeM)
            fun at(p: MapPoint) = Offset(
                (size.width / 2 + p.east * scale).toFloat(),
                (size.height / 2 - p.north * scale).toFloat(),
            )
            drawLine(GRID, Offset(size.width / 2, 0f), Offset(size.width / 2, size.height))
            drawLine(GRID, Offset(0f, size.height / 2), Offset(size.width, size.height / 2))
            if (map.ellipseOutline.isNotEmpty()) {
                val outline = Path().apply {
                    map.ellipseOutline.forEachIndexed { i, p -> if (i == 0) moveTo(at(p).x, at(p).y) else lineTo(at(p).x, at(p).y) }
                }
                drawPath(outline, ORANGE, style = Stroke(1.5.dp.toPx()))
            }
            square(at(MapPoint(0.0, 0.0)), ORANGE, filled = true, half = 2.5.dp.toPx())
            label(measurer, "N", Offset(size.width / 2 + 3.dp.toPx(), 0f), labelStyle)
            label(measurer, "${fixed(2 * sizeM, 0)} m across", Offset(3.dp.toPx(), size.height - 14.dp.toPx()), labelStyle)
        }
    }
}

private fun DrawScope.label(measurer: TextMeasurer, text: String, topLeft: Offset, style: TextStyle) {
    drawText(measurer, text, topLeft, style)
}

/** A triangle centred on [p], pointing up or down. */
private fun DrawScope.triangle(p: Offset, up: Boolean, color: Color) {
    val r = 6.dp.toPx()
    val tip = if (up) -r else r
    val path = Path().apply {
        moveTo(p.x, p.y + tip)
        lineTo(p.x - r, p.y - tip)
        lineTo(p.x + r, p.y - tip)
        close()
    }
    drawPath(path, color)
}

/** A square centred on [p]. */
private fun DrawScope.square(p: Offset, color: Color, filled: Boolean, half: Float = 6.dp.toPx()) {
    val topLeft = p - Offset(half, half)
    if (filled) {
        drawRect(color, topLeft, Size(2 * half, 2 * half))
    } else {
        drawRect(color, topLeft, Size(2 * half, 2 * half), style = Stroke(2.dp.toPx()))
    }
}
