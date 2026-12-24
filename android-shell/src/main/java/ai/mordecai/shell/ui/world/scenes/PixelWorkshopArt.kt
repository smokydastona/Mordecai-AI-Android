package ai.mordecai.shell.ui.world.scenes

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import ai.mordecai.shell.ui.pixel.PixelColors
import ai.mordecai.shell.ui.pixel.toColor
import ai.mordecai.shell.ui.world.PixelSceneClock

/** Project-authored procedural workshop geometry with crisp rectangular forms. */
@Composable
fun PixelWorkshopBackground(clock: PixelSceneClock, modifier: Modifier = Modifier) {
    val phase = (clock.elapsedMillis % 2400L).toFloat() / 2400f
    val lanternPulse = 0.78f + 0.12f * kotlin.math.sin(phase * Math.PI * 2.0).toFloat()

    Canvas(modifier = modifier.fillMaxSize()) {
        val w = size.width
        val h = size.height
        val unit = (w / 96f).coerceAtLeast(2f)

        drawRect(PixelColors.Midnight.toColor(), size = size)
        drawCircle(PixelColors.Moonlight.toColor().copy(alpha = 0.12f), w * 0.22f, Offset(w * 0.78f, h * 0.18f))
        drawRect(PixelColors.Forest.toColor(), Offset(0f, h * 0.60f), Size(w, h * 0.40f))

        // Distant roofline and chimney silhouettes.
        drawRect(PixelColors.Charcoal.toColor(), Offset(w * 0.08f, h * 0.40f), Size(w * 0.30f, h * 0.20f))
        drawRect(PixelColors.Charcoal.toColor(), Offset(w * 0.16f, h * 0.31f), Size(w * 0.14f, h * 0.10f))
        drawRect(PixelColors.Charcoal.toColor(), Offset(w * 0.72f, h * 0.36f), Size(w * 0.20f, h * 0.24f))
        drawRect(PixelColors.DeepWood.toColor(), Offset(w * 0.78f, h * 0.27f), Size(unit * 3f, h * 0.10f))

        // Shelves and small books.
        val shelfLeft = w * 0.06f
        val shelfTop = h * 0.12f
        repeat(3) { row ->
            drawRect(PixelColors.DeepWood.toColor(), Offset(shelfLeft, shelfTop + row * h * 0.13f), Size(w * 0.30f, unit * 2f))
        }
        listOf(0.09f, 0.16f, 0.24f).forEachIndexed { index, x ->
            drawRect(if (index == 1) PixelColors.Brass.toColor() else PixelColors.Sage.toColor(), Offset(w * x, shelfTop - unit * 4f + index * h * 0.13f), Size(unit * 4f, unit * 4f))
        }

        // Window with moonlit panes.
        val window = Offset(w * 0.48f, h * 0.12f)
        val windowSize = Size(w * 0.22f, h * 0.23f)
        drawRect(PixelColors.DeepWood.toColor(), window, windowSize)
        drawRect(PixelColors.Moonlight.toColor().copy(alpha = 0.22f), Offset(window.x + unit * 2f, window.y + unit * 2f), Size(windowSize.width - unit * 4f, windowSize.height - unit * 4f))
        drawRect(PixelColors.DeepWood.toColor(), Offset(window.x + windowSize.width / 2f - unit, window.y), Size(unit * 2f, windowSize.height))
        drawRect(PixelColors.DeepWood.toColor(), Offset(window.x, window.y + windowSize.height / 2f - unit), Size(windowSize.width, unit * 2f))

        // Workbench, papers, and iron legs.
        drawRect(PixelColors.DeepWood.toColor(), Offset(w * 0.30f, h * 0.63f), Size(w * 0.48f, unit * 4f))
        drawRect(PixelColors.Charcoal.toColor(), Offset(w * 0.34f, h * 0.67f), Size(unit * 3f, h * 0.24f))
        drawRect(PixelColors.Charcoal.toColor(), Offset(w * 0.71f, h * 0.67f), Size(unit * 3f, h * 0.24f))
        drawRect(PixelColors.Brass.toColor(), Offset(w * 0.42f, h * 0.56f), Size(unit * 8f, unit * 3f))
        drawRect(PixelColors.Parchment.toColor(), Offset(w * 0.53f, h * 0.56f), Size(unit * 7f, unit * 3f))

        // Lanterns are the warm focal points and pulse with the shared clock.
        drawRect(PixelColors.DeepWood.toColor(), Offset(w * 0.38f, h * 0.31f), Size(unit * 5f, unit * 7f))
        drawRect(PixelColors.Lantern.toColor().copy(alpha = lanternPulse), Offset(w * 0.40f, h * 0.34f), Size(unit, unit * 3f))
        drawRect(PixelColors.DeepWood.toColor(), Offset(w * 0.86f, h * 0.47f), Size(unit * 5f, unit * 7f))
        drawRect(PixelColors.Lantern.toColor().copy(alpha = lanternPulse), Offset(w * 0.88f, h * 0.50f), Size(unit, unit * 3f))
    }
}

@Composable
fun PixelWorkshopForeground(modifier: Modifier = Modifier) {
    Canvas(modifier = modifier.fillMaxSize()) {
        val w = size.width
        val h = size.height
        val unit = (w / 96f).coerceAtLeast(2f)
        drawRect(PixelColors.DeepWood.toColor(), Offset(0f, h * 0.91f), Size(w, unit * 3f))
        drawRect(PixelColors.Charcoal.toColor(), Offset(w * 0.08f, h * 0.84f), Size(unit * 7f, unit * 7f))
        drawRect(PixelColors.Moss.toColor(), Offset(w * 0.10f, h * 0.81f), Size(unit * 3f, unit * 3f))
        drawRect(PixelColors.Copper.toColor(), Offset(w * 0.82f, h * 0.84f), Size(unit * 6f, unit * 6f))
        drawRect(PixelColors.Brass.toColor(), Offset(w * 0.84f, h * 0.81f), Size(unit * 2f, unit * 2f))
    }
}
