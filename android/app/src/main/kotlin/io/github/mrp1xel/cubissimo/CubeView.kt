package io.github.mrp1xel.cubissimo

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import kotlin.math.cos
import kotlin.math.min

val STICKER_COLORS = mapOf(
    'U' to Color(0xFFFFFFFF), 'D' to Color(0xFFFFD600), 'F' to Color(0xFF29C740),
    'B' to Color(0xFF2563EB), 'R' to Color(0xFFE33333), 'L' to Color(0xFFFF7A00),
)
private val UNKNOWN = Color(0xFF9EA1A8)
private val BODY = Color(0xFF121214)
private val COS30 = cos(Math.PI / 6).toFloat()

@Composable
fun CubeView(state: String?, flat: Boolean, modifier: Modifier = Modifier) {
    val description = when {
        state == null -> "État du cube inconnu"
        state == Cube.SOLVED -> "Cube résolu"
        else -> "État actuel du cube, mélangé"
    }
    Canvas(modifier.semantics { contentDescription = description }) { if (flat) drawNet(state) else draw3d(state) }
}

private fun color(state: String?, i: Int) = state?.let { STICKER_COLORS[it[i]] } ?: UNKNOWN

/** Patron déplié : les six faces. */
private fun DrawScope.drawNet(state: String?) {
    val s = min(size.width / 12.9f, size.height / 9.6f)
    val ox = (size.width - 12.6f * s) / 2
    val oy = (size.height - 9.4f * s) / 2
    val places = mapOf('U' to (1 to 0), 'L' to (0 to 1), 'F' to (1 to 1), 'R' to (2 to 1), 'B' to (3 to 1), 'D' to (1 to 2))
    for ((face, place) in places) {
        val base = Cube.FACES.indexOf(face) * 9
        for (i in 0 until 9) {
            val corner = Offset(
                ox + (place.first * 3.2f + i % 3) * s + s * .05f,
                oy + (place.second * 3.2f + i / 3) * s + s * .05f,
            )
            val square = Size(s * .9f, s * .9f)
            val radius = CornerRadius(s * .16f)
            drawRoundRect(color(state, base + i), corner, square, radius)
            drawRoundRect(Color(0x59000000), corner, square, radius, Stroke(1f))
        }
    }
}

/** Vue isométrique : haut, droite, avant. */
private fun DrawScope.draw3d(state: String?) {
    val scale = min(size.width / 5.6f, size.height / 6.4f)
    fun project(x: Float, y: Float, z: Float) =
        Offset(center.x + (x - z) * COS30 * scale, center.y + ((x + z) * .5f - y) * scale)

    val path = Path()
    Cube.STICKERS.forEachIndexed { i, (position, normal) ->
        if (normal.x + normal.y + normal.z < 0) return@forEachIndexed
        for ((half, color) in listOf(.5f to BODY, .43f to color(state, i))) {
            path.reset()
            listOf(-1 to -1, 1 to -1, 1 to 1, -1 to 1).forEachIndexed { k, (a, b) ->
                val da = a * half
                val db = b * half
                val x = position.x + normal.x * .5f
                val y = position.y + normal.y * .5f
                val z = position.z + normal.z * .5f
                val point = when {
                    normal.x != 0 -> project(x, y + da, z + db)
                    normal.y != 0 -> project(x + da, y, z + db)
                    else -> project(x + da, y + db, z)
                }
                if (k == 0) path.moveTo(point.x, point.y) else path.lineTo(point.x, point.y)
            }
            path.close()
            drawPath(path, color)
        }
    }
}
