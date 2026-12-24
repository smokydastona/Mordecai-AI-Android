package ai.mordecai.shell.ui.pixel

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CornerBasedShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Reusable pixel components — Lantern & Iron
// Each component supports applicable states: default, focused, pressed,
// selected, disabled, loading, error, success.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelPanel — nine-slice style panel surface
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelPanel(
    modifier: Modifier = Modifier,
    shape: CornerBasedShape = PixelShape.Factory.Md,
    border: BorderStroke? = PixelStrokes.Standard,
    content: @Composable () -> Unit,
) {
    Surface(
        modifier = modifier,
        color = MaterialTheme.colorScheme.surface,
        contentColor = MaterialTheme.colorScheme.onSurface,
        shape = shape,
        tonalElevation = 2.dp,
        border = border,
        content = content
    )
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelCard
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelCard(
    modifier: Modifier = Modifier,
    shape: CornerBasedShape = PixelShape.Factory.Md,
    border: BorderStroke? = PixelStrokes.Hairline,
    content: @Composable () -> Unit,
) {
    Surface(
        modifier = modifier,
        color = MaterialTheme.colorScheme.surfaceVariant,
        contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
        shape = shape,
        tonalElevation = 1.dp,
        border = border,
        content = content
    )
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelButton — minimum 48dp touch target, full state support
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    selected: Boolean = false,
    loading: Boolean = false,
    error: Boolean = false,
    success: Boolean = false,
    content: @Composable () -> Unit,
) {
    val interactionSource = remember { MutableInteractionSource() }
    val backgroundColor = when {
        error -> PixelColors.Copper.toColor()
        success -> PixelColors.Moss.toColor()
        selected -> PixelColors.Selected.toColor()
        enabled -> PixelColors.Brass.toColor()
        else -> PixelColors.Disabled.toColor()
    }

    val textColor = when {
        !enabled -> PixelColors.TextMuted.toColor()
        error -> Color(0xFFFFFFFF)
        success -> Color(0xFFFFFFFF)
        else -> PixelColors.TextOnBrass.toColor()
    }

    Box(
        modifier = modifier
            .widthIn(min = PixelSpacing.MinTouchTarget)
            .heightIn(min = PixelSpacing.MinTouchTarget)
            .clickable(
                interactionSource = interactionSource,
                enabled = enabled && !loading,
                onClick = onClick
            ),
    ) {
        PixelPanel(
            modifier = Modifier.fillMaxSize(),
            shape = PixelShape.Factory.Sm,
            border = when {
                error -> PixelStrokes.Error
                success -> PixelStrokes.Success
                enabled -> PixelStrokes.Standard
                else -> null
            },
        ) {
            Column(
                modifier = Modifier.fillMaxSize(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center
            ) {
                content()
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelIconButton — minimum 48dp touch target
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelIconButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    selected: Boolean = false,
    icon: @Composable () -> Unit,
    accessibilityLabel: String,
) {
    val color = when {
        selected -> PixelColors.Selected.toColor()
        enabled -> PixelColors.Brass.toColor()
        else -> PixelColors.Disabled.toColor()
    }

    Box(
        modifier = modifier
            .size(PixelSpacing.MinTouchTarget)
            .clickable(enabled = enabled, onClick = onClick),
        contentDescription = accessibilityLabel
    ) {
        PixelPanel(
            modifier = Modifier.fillMaxSize(),
            shape = PixelShape.Factory.Xs,
            border = if (enabled) PixelStrokes.Hairline else null
        ) {
            Column(
                modifier = Modifier.fillMaxSize(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center
            ) {
                icon()
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelTextField
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelTextField(
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    label: String? = null,
    error: Boolean = false,
    placeholder: String? = null,
) {
    val borderColor = when {
        error -> PixelColors.Copper.toColor()
        enabled -> PixelColors.OutlineDefault.toColor()
        else -> PixelColors.Disabled.toColor()
    }

    PixelCard(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = PixelSpacing.MinTouchTarget),
        shape = PixelShape.Factory.Sm,
        border = BorderStroke(2.dp, borderColor)
    ) {
        Column(
            modifier = Modifier.padding(PixelSpacing.Sm),
            horizontalAlignment = Alignment.Start
        ) {
            label?.let {
                Text(
                    text = it,
                    style = PixelTypeStyles.Caption,
                    color = if (enabled) PixelColors.TextMuted.toColor() else PixelColors.Disabled.toColor()
                )
            }
            BasicTextField(
                value = value,
                onValueChange = onValueChange,
                enabled = enabled,
                textStyle = PixelTypeStyles.Body.copy(
                    color = if (enabled) PixelColors.Parchment.toColor() else PixelColors.TextMuted.toColor(),
                ),
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = PixelSpacing.MinTouchTarget),
                decorationBox = { innerTextField ->
                    Box(modifier = Modifier.fillMaxWidth()) {
                        if (value.isEmpty() && placeholder != null) {
                            Text(
                                text = placeholder,
                                style = PixelTypeStyles.Body,
                                color = PixelColors.TextMuted.toColor(),
                            )
                        }
                        innerTextField()
                    }
                },
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelToggle
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelToggle(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    label: String? = null,
) {
    val color = when {
        checked -> PixelColors.Brass.toColor()
        enabled -> PixelColors.OutlineDefault.toColor()
        else -> PixelColors.Disabled.toColor()
    }

    Row(
        modifier = modifier
            .clickable(enabled = enabled, onClick = { onCheckedChange(!checked) })
            .fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        PixelPanel(
            modifier = Modifier.size(40.dp).padding(4.dp),
            shape = PixelShape.Factory.Full,
            border = BorderStroke(2.dp, color)
        ) {
            if (checked) {
                Box(
                    modifier = Modifier.size(24.dp).background(color.toColor())
                ) {
                    // checked mark drawn via pixel art in screen modules
                }
            }
        }

        label?.let {
            Text(
                text = it,
                style = PixelTypeStyles.Label,
                color = if (enabled) PixelColors.Parchment.toColor() else PixelColors.TextMuted.toColor(),
                modifier = Modifier.padding(start = PixelSpacing.Sm)
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelCheckbox
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelCheckbox(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    label: String? = null,
) {
    val color = when {
        checked -> PixelColors.Moss.toColor()
        enabled -> PixelColors.OutlineDefault.toColor()
        else -> PixelColors.Disabled.toColor()
    }

    Row(
        modifier = modifier
            .clickable(enabled = enabled, onClick = { onCheckedChange(!checked) })
            .fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        PixelPanel(
            modifier = Modifier.size(PixelSpacing.IconMedium),
            shape = PixelShape.Factory.Xs,
            border = BorderStroke(2.dp, color)
        ) {
            if (checked) {
                Box(
                    modifier = Modifier.size(16.dp).background(color.toColor())
                ) { }
            }
        }

        label?.let {
            Text(
                text = it,
                style = PixelTypeStyles.Label,
                color = if (enabled) PixelColors.Parchment.toColor() else PixelColors.TextMuted.toColor(),
                modifier = Modifier.padding(start = PixelSpacing.Sm)
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelRadioButton
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelRadioButton(
    selected: Boolean,
    onSelected: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    label: String? = null,
) {
    val color = when {
        selected -> PixelColors.Brass.toColor()
        enabled -> PixelColors.OutlineDefault.toColor()
        else -> PixelColors.Disabled.toColor()
    }

    Row(
        modifier = modifier
            .clickable(enabled = enabled, onClick = onSelected)
            .fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        PixelPanel(
            modifier = Modifier.size(PixelSpacing.IconMedium),
            shape = PixelShape.Factory.Full,
            border = BorderStroke(2.dp, color)
        ) {
            if (selected) {
                Box(modifier = Modifier.size(12.dp).background(color.toColor())) { }
            }
        }

        label?.let {
            Text(
                text = it,
                style = PixelTypeStyles.Label,
                color = if (enabled) PixelColors.Parchment.toColor() else PixelColors.TextMuted.toColor(),
                modifier = Modifier.padding(start = PixelSpacing.Sm)
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelSlider
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelSlider(
    value: Float,
    onValueChange: (Float) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        PixelPanel(
            modifier = Modifier.weight(1f).height(4.dp),
            shape = PixelShape.Factory.None,
            border = BorderStroke(1.dp, PixelColors.OutlineVariant.toColor())
        ) { }

        Box(
            modifier = Modifier
                .size(20.dp)
                .clickable(enabled = enabled, onClick = { onValueChange(value) }),
        ) {
            PixelPanel(
                modifier = Modifier.fillMaxSize(),
                shape = PixelShape.Factory.Full,
                border = BorderStroke(2.dp, PixelColors.Brass.toColor())
            ) { }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelProgressBar — discrete segments
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelProgressBar(
    progress: Float, // 0f to 1f
    modifier: Modifier = Modifier,
    segments: Int = 8,
    error: Boolean = false,
    success: Boolean = false,
) {
    val fillColor = when {
        error -> PixelColors.Copper.toColor()
        success -> PixelColors.Moss.toColor()
        else -> PixelColors.Lantern.toColor()
    }

    PixelPanel(
        modifier = modifier.fillMaxWidth().height(8.dp),
        shape = PixelShape.Factory.Xs,
        border = BorderStroke(1.dp, PixelColors.OutlineDefault.toColor())
    ) {
        Row(modifier = Modifier.fillMaxSize()) {
            (0 until segments).forEach { index ->
                val segmentOn = (index.toFloat() / segments) <= progress
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .clickable(onClick = { /* no-op visual segment */ }),
                ) {
                    PixelPanel(
                        modifier = Modifier.fillMaxSize(),
                        shape = PixelShape.Factory.None,
                        border = BorderStroke(1.dp, PixelColors.OutlineVariant.toColor())
                    ) {
                        if (segmentOn) {
                            Box(
                                modifier = Modifier.fillMaxSize().background(fillColor.toColor())
                            ) { }
                        }
                    }
                }
            }
        }
    }
}


