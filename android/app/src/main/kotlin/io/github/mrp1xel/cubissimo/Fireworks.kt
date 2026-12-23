package io.github.mrp1xel.cubissimo

import android.animation.ValueAnimator
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.unit.dp
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.min
import kotlin.math.sin
import kotlin.random.Random

private const val BURSTS = 9
private const val SPARKS = 60
private const val RISE = 0.55f          // durées de la montée et de l'explosion, en secondes
private const val LIFE = 1.7f
private const val TOTAL = (BURSTS - 1) * .33f + RISE + LIFE

private class Spark(val x: Float, val y: Float, val life: Float)
private class Burst(val at: Float, val x: Float, val y: Float, val size: Float, val sparks: List<Spark>, val colors: List<Color>)

private fun random(from: Double, until: Double) = Random.nextDouble(from, until).toFloat()

private fun bursts(): List<Burst> {
    val palette = "DFBRL".map { STICKER_COLORS.getValue(it) }       // sans le blanc, invisible en clair
    return List(BURSTS) { i ->
        val sparks = List(SPARKS) { k ->
            val angle = (2 * PI * k / SPARKS).toFloat() + random(-.05, .05)
            val speed = listOf(1f, 1f, .6f).random() * random(.85, 1.1)
            Spark(cos(angle) * speed, sin(angle) * speed, random(.7, 1.0))
        }
        Burst(i * .33f, random(.12, .88), random(.15, .5), random(.8, 1.2), sparks, palette.shuffled().take(2))
    }
}

/** Feu d'artifice joué une fois pour chaque nouvelle valeur non nulle de show ; 0 l'arrête. Laisse passer les appuis. */
@Composable
fun Fireworks(show: Int, played: Int, onPlayed: (Int) -> Unit, modifier: Modifier = Modifier) {
    val bursts = remember(show) { bursts() }
    var time by remember(show) { mutableFloatStateOf(-1f) }
    LaunchedEffect(show) {
        if (show == 0 || show == played) return@LaunchedEffect
        onPlayed(show)
        if (!ValueAnimator.areAnimatorsEnabled()) return@LaunchedEffect     // animations désactivées sur le téléphone
        val start = withFrameNanos { it }
        do time = withFrameNanos { (it - start) / 1e9f } while (time < TOTAL)
        time = -1f
    }
    if (time >= 0) Canvas(modifier) { for (burst in bursts) draw(burst, time - burst.at) }
}

private fun DrawScope.draw(b: Burst, now: Float) {
    val unit = min(size.width, size.height)
    val x = b.x * size.width
    val y = b.y * size.height
    if (now in 0f..RISE) {                      // la fusée monte
        val p = 1 - (1 - now / RISE) * (1 - now / RISE)
        val head = size.height + (y - size.height) * p
        val tail = min(size.height, head + unit * .06f * (1 - p) + 4.dp.toPx())
        drawLine(b.colors[0].copy(alpha = .9f), Offset(x, head), Offset(x, tail), 3.dp.toPx(), StrokeCap.Round)
    } else if (now in RISE..RISE + LIFE) {      // les étincelles s'écartent, freinent et retombent
        val t = now - RISE
        val before = maxOf(0f, t - .07f)
        val reach = unit * .27f * b.size
        val spread = 1 - exp(-3 * t)
        val spreadBefore = 1 - exp(-3 * before)
        b.sparks.forEachIndexed { i, s ->
            val left = 1 - t / (LIFE * s.life)
            if (left <= 0) return@forEachIndexed
            drawLine(
                b.colors[i % 2].copy(alpha = min(1f, left * 1.6f)),
                Offset(x + s.x * reach * spreadBefore, y + s.y * reach * spreadBefore + unit * .07f * before * before),
                Offset(x + s.x * reach * spread, y + s.y * reach * spread + unit * .07f * t * t),
                (1.5f + 2.5f * left).dp.toPx(), StrokeCap.Round,
            )
        }
    }
}
