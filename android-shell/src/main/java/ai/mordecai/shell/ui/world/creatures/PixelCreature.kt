package ai.mordecai.shell.ui.world.creatures

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import kotlinx.coroutines.isActive
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import ai.mordecai.shell.ui.pixel.PixelAssets

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelCreature — Compose renderable creature.
// Draws the current frame of the creature's sprite sheet at the given
// position. Touch triggers the creature's reaction (non-blocking, optional).
// Decorative creatures are excluded from accessibility navigation.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelCreature(
    definition: CreatureDefinition,
    player: CreatureAnimationPlayer,
    x: Float,
    y: Float,
    scale: Float = 1f,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
) {
    val context = LocalContext.current
    val sheet = remember(definition.animation.androidSheet) {
        PixelAssets.getImageBitmap(context, definition.animation.androidSheet)
    }

    LaunchedEffect(player) {
        while (isActive) {
            withFrameNanos { player.update(System.currentTimeMillis()) }
        }
    }

    val creatureModifier = Modifier
        .size(
            (definition.displaySizePx * scale).dp.coerceAtLeast(8.dp),
            (definition.displaySizePx * scale).dp.coerceAtLeast(8.dp),
        )
        .let { if (onClick != null) it.clickable(onClick = onClick) else it }
        .drawBehind {
            if (sheet != null) {
                drawCreatureFrame(
                    sheet = sheet,
                    frameIndex = player.currentFrame,
                    frameWidth = definition.animation.frameWidthPx,
                    frameHeight = definition.animation.frameHeightPx,
                    sheetWidth = definition.animation.sheetWidthPx,
                )
            }
        }

    Box(modifier = modifier.then(creatureModifier))
}

private fun DrawScope.drawCreatureFrame(
    sheet: ImageBitmap,
    frameIndex: Int,
    frameWidth: Int,
    frameHeight: Int,
    sheetWidth: Int,
) {
    if (frameWidth <= 0 || frameHeight <= 0 || sheetWidth <= 0) return
    val frameX = (frameIndex * frameWidth).coerceAtLeast(0)
    val srcLeft = frameX
    val srcTop = 0
    // Draw the cropped frame into the full canvas.
    drawImage(
        image = sheet,
        srcOffset = IntOffset(srcLeft, srcTop),
        srcSize = IntSize(frameWidth, frameHeight),
        dstOffset = IntOffset(0, 0),
        dstSize = IntSize(size.width.toInt(), size.height.toInt()),
        filterQuality = FilterQuality.None,
    )
}
