package ai.mordecai.shell.ui.pixel

import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Typography tokens — Compose adapter
// Pixel-inspired display font for branding/headings/navigation; readable body
// font for long text; monospace development font for code/terminal/logs.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object PixelFonts {
    const val PixelDisplay = "Press Start 2P"
    const val Body = "Inter"
    const val Code = "JetBrains Mono"
}

object PixelTypeStyles {
    val Display = TextStyle(
        fontFamily = FontFamily(PixelFonts.PixelDisplay),
        fontSize = PixelTokens.Size.Display,
        fontWeight = FontWeight.Bold,
        lineHeight = 1.2.em
    )
    val Heading = TextStyle(
        fontFamily = FontFamily(PixelFonts.PixelDisplay),
        fontSize = PixelTokens.Size.Heading,
        fontWeight = FontWeight.Bold,
        lineHeight = 1.25.em
    )
    val Section = TextStyle(
        fontFamily = FontFamily(PixelFonts.PixelDisplay),
        fontSize = PixelTokens.Size.Section,
        fontWeight = FontWeight.Medium,
        lineHeight = 1.3.em
    )
    val Body = TextStyle(
        fontFamily = FontFamily(PixelFonts.Body),
        fontSize = PixelTokens.Size.Body,
        fontWeight = FontWeight.Normal,
        lineHeight = 1.5.em
    )
    val Label = TextStyle(
        fontFamily = FontFamily(PixelFonts.Body),
        fontSize = PixelTokens.Size.Label,
        fontWeight = FontWeight.Medium,
        lineHeight = 1.3.em
    )
    val Caption = TextStyle(
        fontFamily = FontFamily(PixelFonts.Body),
        fontSize = PixelTokens.Size.Caption,
        fontWeight = FontWeight.Normal,
        lineHeight = 1.3.em
    )
    val Code = TextStyle(
        fontFamily = FontFamily(PixelFonts.Code),
        fontSize = PixelTokens.Size.Code,
        fontWeight = FontWeight.Normal,
        lineHeight = 1.4.em
    )
    val Terminal = TextStyle(
        fontFamily = FontFamily(PixelFonts.Code),
        fontSize = PixelTokens.Size.Terminal,
        fontWeight = FontWeight.Normal,
        lineHeight = 1.4.em
    )
}
