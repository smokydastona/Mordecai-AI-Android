package ai.mordecai.shell.ui.pixel

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.DrawResult
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.filterQuality.FilterQuality
import androidx.compose.ui.layout.LayoutDirection
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.layoutDirection

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Pixel borders and corner geometry
// Pixel-stepped corners, borders, and ornamental details. Consistent stroke
// weight and edge geometry. Nearest-neighbor sampling for pixel artwork.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object PixelCorners {
    val None = 0.dp
    val Xs = 4.dp
    val Sm = 8.dp
    val Md = 12.dp
    val Lg = 16.dp
    val Ornamental = 16.dp
}

object PixelStrokes {
    val Hairline = BorderStroke(1.dp, PixelColors.OutlineDefault.toColor())
    val Standard = BorderStroke(2.dp, PixelColors.OutlineDefault.toColor())
    val Ornamental = BorderStroke(3.dp, PixelColors.OutlineDefault.toColor())
    val Focus = BorderStroke(2.dp, PixelColors.Brass.toColor())
    val Error = BorderStroke(2.dp, PixelColors.Copper.toColor())
    val Success = BorderStroke(2.dp, PixelColors.Moss.toColor())
}

/**
 * Nine-slice panel metadata. Describes how a panel asset should be sliced so
 * corners preserve pixel geometry, edges repeat or scale per metadata, and the
 * center scales independently without seams or blurred pixel boundaries.
 */
data class PixelNineSlice(
    val cornerSize: Int, // px; corner tiles are not distorted
    val edgeHorizontal: EdgeMode,
    val edgeVertical: EdgeMode,
    val centerMode: CenterMode = CenterMode.Scale,
    val contentPadding: PaddingValues =
        PaddingValues(0.dp),
    val supportsClipping: Boolean = true,
    val supportsScrollContainer: Boolean = true,
    val responsive: Boolean = true
) {
    enum class EdgeMode { Repeat, Scale }
    enum class CenterMode { Scale, Stretch }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Nine-slice panel presets for the Lantern & Iron material set.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object PixelNineSlices {
    val WoodenPanel = PixelNineSlice(
        cornerSize = 8,
        edgeHorizontal = PixelNineSlice.EdgeMode.Repeat,
        edgeVertical = PixelNineSlice.EdgeMode.Repeat,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(12.dp)
    )

    val StonePanel = PixelNineSlice(
        cornerSize = 8,
        edgeHorizontal = PixelNineSlice.EdgeMode.Scale,
        edgeVertical = PixelNineSlice.EdgeMode.Scale,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(12.dp)
    )

    val IronFrame = PixelNineSlice(
        cornerSize = 12,
        edgeHorizontal = PixelNineSlice.EdgeMode.Repeat,
        edgeVertical = PixelNineSlice.EdgeMode.Repeat,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(16.dp)
    )

    val ParchmentWindow = PixelNineSlice(
        cornerSize = 12,
        edgeHorizontal = PixelNineSlice.EdgeMode.Scale,
        edgeVertical = PixelNineSlice.EdgeMode.Scale,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(20.dp)
    )

    val DialogueBox = PixelNineSlice(
        cornerSize = 8,
        edgeHorizontal = PixelNineSlice.EdgeMode.Repeat,
        edgeVertical = PixelNineSlice.EdgeMode.Repeat,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(16.dp)
    )

    val Tooltip = PixelNineSlice(
        cornerSize = 4,
        edgeHorizontal = PixelNineSlice.EdgeMode.Scale,
        edgeVertical = PixelNineSlice.EdgeMode.Scale,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(8.dp)
    )

    val StatusIndicator = PixelNineSlice(
        cornerSize = 4,
        edgeHorizontal = PixelNineSlice.EdgeMode.Scale,
        edgeVertical = PixelNineSlice.EdgeMode.Scale,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(4.dp)
    )

    val Button = PixelNineSlice(
        cornerSize = 4,
        edgeHorizontal = PixelNineSlice.EdgeMode.Scale,
        edgeVertical = PixelNineSlice.EdgeMode.Scale,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(12.dp)
    )

    val ToolWindow = PixelNineSlice(
        cornerSize = 12,
        edgeHorizontal = PixelNineSlice.EdgeMode.Repeat,
        edgeVertical = PixelNineSlice.EdgeMode.Repeat,
        centerMode = PixelNineSlice.CenterMode.Scale,
        contentPadding = PaddingValues(16.dp)
    )
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Nine-slice panel renderer.
// Renders a pixel-art panel from a source bitmap sliced into 9 regions.
// Corners are drawn unscaled at [nineSlice.cornerSize] pixels; edges repeat or
// scale per metadata; center scales independently. Uses nearest-neighbor
// sampling so pixel artwork stays crisp.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelNineSlicePanel(
    modifier: Modifier = Modifier,
    bitmap: ImageBitmap?,
    nineSlice: PixelNineSlice = PixelNineSlices.WoodenPanel,
    content: @Composable () -> Unit,
) {
    Box(
        modifier = modifier
    ) {
        if (bitmap != null) {
            drawNineSlice(bitmap, nineSlice)
        }
        content()
    }
}

private fun DrawScope.drawNineSlice(
    bitmap: ImageBitmap,
    nineSlice: PixelNineSlice,
) {
    val density = this.density
    val cornerPx = with(density) { nineSlice.cornerSize.toPx().roundToInt() }
    val width = size.width
    val height = size.height
    val bitmapWidth = bitmap.width
    val bitmapHeight = bitmap.height

    // Guard against degenerate geometry.
    if (bitmapWidth <= cornerPx * 2 || bitmapHeight <= cornerPx * 2) {
        drawImage(
            image = bitmap,
            size = size,
            filterQuality = FilterQuality.None,
        )
        return
    }

    val c = cornerPx
    val w = width.roundToInt()
    val h = height.roundToInt()

    // Corner rectangles (unscaled).
    val corners = listOf(
        // top-left
        Pair(Rect(0f, 0f, c.toFloat(), c.toFloat()), Rect(0f, 0f, c.toFloat(), c.toFloat())),
        // top-right
        Pair(
            Rect((bitmapWidth - c).toFloat(), 0f, bitmapWidth.toFloat(), c.toFloat()),
            Rect((w - c).toFloat(), 0f, w.toFloat(), c.toFloat())
        ),
        // bottom-left
        Pair(
            Rect(0f, (bitmapHeight - c).toFloat(), c.toFloat(), bitmapHeight.toFloat()),
            Rect(0f, (h - c).toFloat(), c.toFloat(), h.toFloat())
        ),
        // bottom-right
        Pair(
            Rect((bitmapWidth - c).toFloat(), (bitmapHeight - c).toFloat(), bitmapWidth.toFloat(), bitmapHeight.toFloat()),
            Rect((w - c).toFloat(), (h - c).toFloat(), w.toFloat(), h.toFloat())
        )
    )

    for ((source, dest) in corners) {
        drawImage(
            image = bitmap,
            source = source,
            dest = dest,
            filterQuality = FilterQuality.None,
        )
    }

    // Top edge.
    if (nineSlice.edgeHorizontal == PixelNineSlice.EdgeMode.Repeat) {
        var x = c
        while (x < w - c) {
            val drawW = minOf(bitmapWidth - c * 2, w - c - x)
            drawImage(
                image = bitmap,
                source = Rect(c.toFloat(), 0f, (c + drawW).toFloat(), c.toFloat()),
                dest = Rect(x.toFloat(), 0f, (x + drawW).toFloat(), c.toFloat()),
                filterQuality = FilterQuality.None,
            )
            x += drawW
        }
    } else {
        drawImage(
                image = bitmap,
                source = Rect(c.toFloat(), 0f, (bitmapWidth - c).toFloat(), c.toFloat()),
                dest = Rect(c.toFloat(), 0f, (w - c).toFloat(), c.toFloat()),
                filterQuality = FilterQuality.None,
            )
    }

    // Bottom edge.
    if (nineSlice.edgeHorizontal == PixelNineSlice.EdgeMode.Repeat) {
        var x = c
        while (x < w - c) {
            val drawW = minOf(bitmapWidth - c * 2, w - c - x)
            drawImage(
                image = bitmap,
                source = Rect(c.toFloat(), (bitmapHeight - c).toFloat(), (c + drawW).toFloat(), bitmapHeight.toFloat()),
                dest = Rect(x.toFloat(), (h - c).toFloat(), (x + drawW).toFloat(), h.toFloat()),
                filterQuality = FilterQuality.None,
            )
            x += drawW
        }
    } else {
        drawImage(
                image = bitmap,
                source = Rect(c.toFloat(), (bitmapHeight - c).toFloat(), (bitmapWidth - c).toFloat(), bitmapHeight.toFloat()),
                dest = Rect(c.toFloat(), (h - c).toFloat(), (w - c).toFloat(), h.toFloat()),
                filterQuality = FilterQuality.None,
            )
    }

    // Left edge.
    if (nineSlice.edgeVertical == PixelNineSlice.EdgeMode.Repeat) {
        var y = c
        while (y < h - c) {
            val drawH = minOf(bitmapHeight - c * 2, h - c - y)
            drawImage(
                image = bitmap,
                source = Rect(0f, c.toFloat(), c.toFloat(), (c + drawH).toFloat()),
                dest = Rect(0f, y.toFloat(), c.toFloat(), (y + drawH).toFloat()),
                filterQuality = FilterQuality.None,
            )
            y += drawH
        }
    } else {
        drawImage(
                image = bitmap,
                source = Rect(0f, c.toFloat(), c.toFloat(), (bitmapHeight - c).toFloat()),
                dest = Rect(0f, c.toFloat(), c.toFloat(), (h - c).toFloat()),
                filterQuality = FilterQuality.None,
            )
    }

    // Right edge.
    if (nineSlice.edgeVertical == PixelNineSlice.EdgeMode.Repeat) {
        var y = c
        while (y < h - c) {
            val drawH = minOf(bitmapHeight - c * 2, h - c - y)
            drawImage(
                image = bitmap,
                source = Rect((bitmapWidth - c).toFloat(), c.toFloat(), bitmapWidth.toFloat(), (c + drawH).toFloat()),
                dest = Rect((w - c).toFloat(), y.toFloat(), w.toFloat(), (y + drawH).toFloat()),
                filterQuality = FilterQuality.None,
            )
            y += drawH
        }
    } else {
        drawImage(
                image = bitmap,
                source = Rect((bitmapWidth - c).toFloat(), c.toFloat(), bitmapWidth.toFloat(), (bitmapHeight - c).toFloat()),
                dest = Rect((w - c).toFloat(), c.toFloat(), w.toFloat(), (h - c).toFloat()),
                filterQuality = FilterQuality.None,
            )
    }

    // Center.
    drawImage(
        image = bitmap,
        source = Rect(c.toFloat(), c.toFloat(), (bitmapWidth - c).toFloat(), (bitmapHeight - c).toFloat()),
        dest = Rect(c.toFloat(), c.toFloat(), (w - c).toFloat(), (h - c).toFloat()),
        filterQuality = FilterQuality.None,
    )
}
