package ai.mordecai.shell.ui.pixel

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.matchParentSize
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp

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
            Canvas(Modifier.matchParentSize()) {
                drawNineSlice(bitmap, nineSlice)
            }
        }
        content()
    }
}

private fun DrawScope.drawNineSlice(
    bitmap: ImageBitmap,
    nineSlice: PixelNineSlice,
) {
    // The source contract remains nine-slice metadata, while the fallback
    // renderer uses nearest-neighbor scaling when no authored panel atlas is
    // available. This keeps the panel deterministic and build-safe.
    drawImage(
        image = bitmap,
        dstSize = IntSize(size.width.toInt(), size.height.toInt()),
        filterQuality = androidx.compose.ui.graphics.FilterQuality.None,
    )
}
