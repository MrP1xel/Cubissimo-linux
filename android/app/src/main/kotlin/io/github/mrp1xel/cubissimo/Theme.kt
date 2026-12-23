package io.github.mrp1xel.cubissimo

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/** Les mêmes couleurs que la version Linux. */
class Palette(
    val dark: Boolean, val bg: Color, val bar: Color, val card: Color, val line: Color, val text: Color,
    val dim: Color, val accent: Color, val button: Color, val select: Color,
    val good: Color, val goodBg: Color, val onGood: Color, val bad: Color,
)

private val LIGHT = Palette(
    dark = false, bg = Color(0xFFF6F5F4), bar = Color(0xFFEBEBEB), card = Color(0xFFFFFFFF), line = Color(0xFFD8D8D8),
    text = Color(0xFF1C1C1E), dim = Color(0xFF5F6673), accent = Color(0xFF2670CC), button = Color(0xFF2670CC),
    select = Color(0xFFDBE9FF), good = Color(0xFF147A34), goodBg = Color(0xFFE6F5EA), onGood = Color(0xFFFFFFFF),
    bad = Color(0xFFB3261E),
)
private val DARK = Palette(
    dark = true, bg = Color(0xFF1B1C20), bar = Color(0xFF25262B), card = Color(0xFF292A30), line = Color(0xFF3D3F47),
    text = Color(0xFFF3F3F5), dim = Color(0xFFA9AFBB), accent = Color(0xFF6AAAF2), button = Color(0xFF2670CC),
    select = Color(0xFF24406A), good = Color(0xFF63D488), goodBg = Color(0xFF1D3A28), onGood = Color(0xFF10231A),
    bad = Color(0xFFFF8A80),
)
private val LocalPalette = staticCompositionLocalOf { LIGHT }

val colors: Palette
    @Composable get() = LocalPalette.current

@Composable
fun CubissimoTheme(dark: Boolean, content: @Composable () -> Unit) {
    val p = if (dark) DARK else LIGHT
    val base = if (dark) darkColorScheme() else lightColorScheme()
    val scheme = base.copy(
        primary = p.accent, onPrimary = if (dark) p.bg else p.card, background = p.bg, onBackground = p.text,
        surface = p.bg, onSurface = p.text, onSurfaceVariant = p.dim, outline = p.line, outlineVariant = p.line,
        surfaceContainer = p.bar, surfaceContainerLow = p.card, surfaceContainerHigh = p.card,
        surfaceContainerHighest = p.card, secondaryContainer = p.select, onSecondaryContainer = p.text, error = p.bad,
    )
    CompositionLocalProvider(LocalPalette provides p) { MaterialTheme(colorScheme = scheme, content = content) }
}
