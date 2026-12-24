package ai.mordecai.shell.ui.pixel

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.ui.unit.dp

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Pixel borders and corner geometry
// Pixel-stepped corners, borders, and ornamental details. Consistent stroke
// weight and edge geometry. Nearest-neighbor sampling for pixel artwork.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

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
