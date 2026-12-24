package ai.mordecai.shell.ui.pixel

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.background
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Additional reusable pixel components — Lantern & Iron
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelStatusIndicator
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelStatusIndicator(
    status: PixelStatus,
    modifier: Modifier = Modifier,
    label: String? = null,
) {
    val (color, dotColor) = when (status) {
        PixelStatus.Active -> PixelColors.Active to PixelColors.Moss
        PixelStatus.Pending -> PixelColors.Pending to PixelColors.Lantern
        PixelStatus.Offline -> PixelColors.Offline to PixelColors.Disabled
        PixelStatus.Blocked -> PixelColors.Blocked to PixelColors.Copper
        PixelStatus.Error -> PixelColors.Error to PixelColors.Copper
        PixelStatus.Success -> PixelColors.Success to PixelColors.Moss
        PixelStatus.Disabled -> PixelColors.Disabled to PixelColors.Disabled
        PixelStatus.Default -> PixelColors.TextMuted to PixelColors.TextMuted
        PixelStatus.Focused -> PixelColors.Brass to PixelColors.Brass
        PixelStatus.Pressed -> PixelColors.Pressed to PixelColors.Pressed
        PixelStatus.Selected -> PixelColors.Selected to PixelColors.Selected
        PixelStatus.Loading -> PixelColors.Pending to PixelColors.Lantern
    }

    Row(
        modifier = modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        PixelPanel(
            modifier = Modifier.size(6.dp),
            shape = PixelShape.Factory.Full,
            border = BorderStroke(1.dp, dotColor.toColor())
        ) { }

        label?.let {
            Text(
                text = it,
                style = PixelTypeStyles.Caption,
                color = color.toColor(),
                modifier = Modifier.padding(start = PixelSpacing.Xs)
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelStatusCard
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelStatusCard(
    title: String,
    value: String,
    detail: String? = null,
    status: PixelStatus = PixelStatus.Active,
    modifier: Modifier = Modifier,
) {
    val accent = when (status) {
        PixelStatus.Active -> PixelColors.Moss.toColor()
        PixelStatus.Pending -> PixelColors.Lantern.toColor()
        PixelStatus.Offline -> PixelColors.Disabled.toColor()
        PixelStatus.Blocked -> PixelColors.Copper.toColor()
        PixelStatus.Error -> PixelColors.Copper.toColor()
        PixelStatus.Success -> PixelColors.Moss.toColor()
        PixelStatus.Disabled -> PixelColors.Disabled.toColor()
        else -> PixelColors.TextMuted.toColor()
    }

    PixelCard(
        modifier = modifier.fillMaxWidth().padding(PixelSpacing.Md),
        shape = PixelShape.Factory.Sm,
        border = BorderStroke(2.dp, accent)
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            Text(text = title, style = PixelTypeStyles.Caption, color = PixelColors.TextMuted.toColor())
            Text(text = value, style = PixelTypeStyles.Body, color = PixelColors.Parchment.toColor())
            detail?.let {
                Text(
                    text = it,
                    style = PixelTypeStyles.Caption,
                    color = PixelColors.TextMuted.toColor(),
                    modifier = Modifier.padding(top = PixelSpacing.Xs)
                )
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelNavigationItem
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelNavigationItem(
    icon: @Composable () -> Unit,
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = PixelSpacing.MinTouchTarget)
            .clickable(onClick = onClick),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(PixelSpacing.Sm)
    ) {
        PixelPanel(
            modifier = Modifier.size(32.dp),
            shape = PixelShape.Factory.Xs,
            border = if (selected) BorderStroke(2.dp, PixelColors.Brass.toColor()) else null
        ) {
            Column(
                modifier = Modifier.fillMaxSize(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center
            ) {
                icon()
            }
        }

        Text(
            text = label,
            style = PixelTypeStyles.Label,
            color = if (selected) PixelColors.Brass.toColor() else PixelColors.Parchment.toColor()
        )
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelTab
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelTab(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = PixelSpacing.MinTouchTarget)
            .clickable(onClick = onClick)
    ) {
        PixelPanel(
            modifier = Modifier.fillMaxSize(),
            shape = PixelShape.Factory.Xs,
            border = if (selected) BorderStroke(2.dp, PixelColors.Brass.toColor()) else null
        ) {
            Text(
                text = label,
                style = PixelTypeStyles.Label,
                color = if (selected) PixelColors.Brass.toColor() else PixelColors.TextMuted.toColor(),
                modifier = Modifier.align(Alignment.Center)
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelTooltip
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelTooltip(
    visible: Boolean,
    text: String,
    modifier: Modifier = Modifier,
) {
    if (!visible) return
    PixelCard(
        modifier = modifier,
        shape = PixelShape.Factory.Xs,
        border = BorderStroke(1.dp, PixelColors.OutlineDefault.toColor())
    ) {
        Text(text = text, style = PixelTypeStyles.Caption, color = PixelColors.Parchment.toColor())
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelDialog
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelDialog(
    onDismissRequest: () -> Unit,
    title: String,
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    PixelPanel(
        modifier = modifier.fillMaxWidth().padding(PixelSpacing.Lg),
        shape = PixelShape.Factory.Md,
        border = BorderStroke(2.dp, PixelColors.OutlineDefault.toColor())
    ) {
        Column(
            modifier = Modifier.fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(PixelSpacing.Sm)
        ) {
            Text(text = title, style = PixelTypeStyles.Heading, color = PixelColors.Parchment.toColor())
            content()
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelConfirmationDialog
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelConfirmationDialog(
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
    title: String,
    message: String,
    confirmLabel: String = "Confirm",
    dismissLabel: String = "Dismiss",
    modifier: Modifier = Modifier,
) {
    PixelDialog(onDismissRequest = onDismiss, title = title, modifier = modifier) {
        Text(text = message, style = PixelTypeStyles.Body, color = PixelColors.Parchment.toColor())
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.End,
            verticalAlignment = Alignment.CenterVertically
        ) {
            PixelButton(onClick = onDismiss, enabled = true, selected = false) {
                Text(text = dismissLabel, style = PixelTypeStyles.Label)
            }
            PixelButton(onClick = onConfirm, enabled = true, selected = true) {
                Text(text = confirmLabel, style = PixelTypeStyles.Label)
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelDropdown
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelDropdown(
    items: List<String>,
    selected: String,
    onSelected: (String) -> Unit,
    modifier: Modifier = Modifier,
    label: String? = null,
) {
    Column(modifier = modifier) {
        label?.let {
            Text(text = it, style = PixelTypeStyles.Caption, color = PixelColors.TextMuted.toColor())
        }
        LazyColumn(
            modifier = Modifier.fillMaxWidth().heightIn(min = PixelSpacing.MinTouchTarget)
        ) {
            items(items) { item ->
                PixelNavigationItem(
                    icon = { },
                    label = item,
                    selected = item == selected,
                    onClick = { onSelected(item) },
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelSnackbar
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelSnackbar(
    message: String,
    modifier: Modifier = Modifier,
    error: Boolean = false,
) {
    val accent = if (error) PixelColors.Copper.toColor() else PixelColors.Brass.toColor()
    PixelCard(
        modifier = modifier.fillMaxWidth().padding(PixelSpacing.Md),
        shape = PixelShape.Factory.Sm,
        border = BorderStroke(2.dp, accent)
    ) {
        Text(text = message, style = PixelTypeStyles.Body, color = PixelColors.Parchment.toColor())
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelToast
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelToast(
    message: String,
    modifier: Modifier = Modifier,
) {
    PixelSnackbar(message = message, modifier = modifier)
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelListItem
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelListItem(
    leading: @Composable () -> Unit,
    title: String,
    subtitle: String? = null,
    selected: Boolean = false,
    onClick: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = PixelSpacing.MinTouchTarget)
            .clickable(onClick = onClick),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(PixelSpacing.Sm)
    ) {
        PixelPanel(
            modifier = Modifier.size(32.dp),
            shape = PixelShape.Factory.Xs,
            border = if (selected) BorderStroke(2.dp, PixelColors.Brass.toColor()) else null
        ) {
            Column(
                modifier = Modifier.fillMaxSize(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center
            ) {
                leading()
            }
        }

        Column(modifier = Modifier.weight(1f)) {
            Text(text = title, style = PixelTypeStyles.Label, color = PixelColors.Parchment.toColor())
            subtitle?.let {
                Text(text = it, style = PixelTypeStyles.Caption, color = PixelColors.TextMuted.toColor())
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelDivider
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelDivider(
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier.fillMaxWidth().height(1.dp).background(PixelColors.OutlineVariant.toColor())
    ) { }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelAvatarFrame
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelAvatarFrame(
    portrait: @Composable () -> Unit,
    name: String,
    expression: String? = null,
    size: Dp = PixelSpacing.IconLarge,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        PixelPanel(
            modifier = Modifier.size(size),
            shape = PixelShape.Factory.Full,
            border = BorderStroke(2.dp, PixelColors.Brass.toColor())
        ) {
            Column(modifier = Modifier.fillMaxSize()) {
                portrait()
            }
        }
        Text(
            text = name,
            style = PixelTypeStyles.Label,
            color = PixelColors.Parchment.toColor(),
            modifier = Modifier.padding(top = PixelSpacing.Xs)
        )
        expression?.let {
            Text(
                text = it,
                style = PixelTypeStyles.Caption,
                color = PixelColors.TextMuted.toColor()
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelTerminalFrame
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelTerminalFrame(
    content: @Composable () -> Unit,
    modifier: Modifier = Modifier,
) {
    PixelPanel(
        modifier = modifier.fillMaxSize(),
        shape = PixelShape.Factory.Md,
        border = BorderStroke(2.dp, PixelColors.OutlineDefault.toColor())
    ) {
        Column(modifier = Modifier.fillMaxSize()) {
            Row(
                modifier = Modifier.fillMaxWidth().padding(PixelSpacing.Sm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "TERMINAL",
                    style = PixelTypeStyles.Caption,
                    color = PixelColors.TextMuted.toColor()
                )
            }
            content()
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelEditorFrame
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelEditorFrame(
    content: @Composable () -> Unit,
    modifier: Modifier = Modifier,
) {
    PixelPanel(
        modifier = modifier.fillMaxSize(),
        shape = PixelShape.Factory.Md,
        border = BorderStroke(2.dp, PixelColors.OutlineDefault.toColor())
    ) {
        Column(modifier = Modifier.fillMaxSize()) {
            Row(
                modifier = Modifier.fillMaxWidth().padding(PixelSpacing.Sm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "EDITOR",
                    style = PixelTypeStyles.Caption,
                    color = PixelColors.TextMuted.toColor()
                )
            }
            content()
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelLoadingIndicator
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelLoadingIndicator(
    modifier: Modifier = Modifier,
) {
    PixelPanel(
        modifier = modifier.size(32.dp),
        shape = PixelShape.Factory.Xs,
        border = BorderStroke(2.dp, PixelColors.Lantern.toColor())
    ) { }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelEmptyState
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelEmptyState(
    title: String,
    detail: String? = null,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Text(text = title, style = PixelTypeStyles.Heading, color = PixelColors.Parchment.toColor())
        detail?.let {
            Text(text = it, style = PixelTypeStyles.Body, color = PixelColors.TextMuted.toColor())
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelErrorState
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelErrorState(
    title: String,
    detail: String? = null,
    onRetry: (() -> Unit)? = null,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Text(text = title, style = PixelTypeStyles.Heading, color = PixelColors.Copper.toColor())
        detail?.let {
            Text(text = it, style = PixelTypeStyles.Body, color = PixelColors.TextMuted.toColor())
        }
        onRetry?.let {
            PixelButton(onClick = it, selected = false) {
                Text(text = "Retry", style = PixelTypeStyles.Label)
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelPermissionCard
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelPermissionCard(
    title: String,
    description: String,
    granted: Boolean,
    onRequest: (() -> Unit)? = null,
    modifier: Modifier = Modifier,
) {
    PixelCard(
        modifier = modifier.fillMaxWidth().padding(PixelSpacing.Md),
        shape = PixelShape.Factory.Sm,
        border = BorderStroke(1.dp, PixelColors.OutlineVariant.toColor())
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            Text(text = title, style = PixelTypeStyles.Label, color = PixelColors.Parchment.toColor())
            Text(text = description, style = PixelTypeStyles.Caption, color = PixelColors.TextMuted.toColor())
            PixelStatusIndicator(
                status = if (granted) PixelStatus.Active else PixelStatus.Blocked,
                label = if (granted) "Granted" else "Not granted"
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelModelCard
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelModelCard(
    name: String,
    capability: String,
    status: PixelStatus,
    modifier: Modifier = Modifier,
) {
    PixelStatusCard(
        title = name,
        value = capability,
        status = status,
        modifier = modifier
    )
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelDeviceCard
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelDeviceCard(
    name: String,
    type: String,
    status: PixelStatus,
    modifier: Modifier = Modifier,
) {
    PixelStatusCard(
        title = name,
        value = type,
        status = status,
        modifier = modifier
    )
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelCodeField — monospace code/log input on a quiet charcoal surface
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelCodeField(
    value: String,
    onValueChange: ((String) -> Unit)? = null,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    error: Boolean = false,
    placeholder: String? = null,
    monospace: Boolean = true,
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
            placeholder?.let {
                Text(
                    text = it,
                    style = PixelTypeStyles.Caption,
                    color = if (enabled) PixelColors.TextMuted.toColor() else PixelColors.Disabled.toColor(),
                    modifier = Modifier.padding(bottom = PixelSpacing.Xs)
                )
            }
            Text(
                text = value.ifEmpty { "" },
                style = if (monospace) PixelTypeStyles.Code else PixelTypeStyles.Body,
                color = if (enabled) PixelColors.Parchment.toColor() else PixelColors.TextMuted.toColor()
            )
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelLabeledTextField — editable field with a composable label
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelLabeledTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: @Composable () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    singleLine: Boolean = false,
    minLines: Int = 1,
    maxLines: Int = Int.MAX_VALUE,
) {
    PixelCard(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = PixelSpacing.MinTouchTarget),
        shape = PixelShape.Factory.Sm,
        border = BorderStroke(2.dp, if (enabled) PixelColors.OutlineDefault.toColor() else PixelColors.Disabled.toColor()),
    ) {
        Column(modifier = Modifier.padding(PixelSpacing.Sm)) {
            label()
            BasicTextField(
                value = value,
                onValueChange = onValueChange,
                enabled = enabled,
                singleLine = singleLine,
                minLines = minLines,
                maxLines = maxLines,
                textStyle = PixelTypeStyles.Body.copy(
                    color = if (enabled) PixelColors.Parchment.toColor() else PixelColors.TextMuted.toColor(),
                ),
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

// PixelStatus enum
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

enum class PixelStatus {
    Default, Focused, Pressed, Selected, Disabled, Loading, Error, Success,
    Active, Pending, Offline, Blocked
}
