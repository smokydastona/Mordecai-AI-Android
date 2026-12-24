package ai.mordecai.shell.ui.pixel

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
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
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Living world and creature components — Lantern & Iron
// These components render decorative environmental surfaces without coupling
// visual decoration to business logic.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelSceneBackground — base layer for a living environment scene
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelSceneBackground(
    color: Color = PixelColors.Midnight.toColor(),
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    Box(
        modifier = modifier.fillMaxSize(),
        contentAlignment = Alignment.Center
    ) {
        PixelPanel(
            modifier = Modifier.fillMaxSize(),
            shape = PixelShape.Factory.None,
            border = null,
            content = content
        )
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelParticleLayer — renders pooled pixel particles on a scene layer
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelParticleLayer(
    particleCount: Int = 0,
    qualityPreset: PixelQualityPreset = PixelQuality.Default,
    modifier: Modifier = Modifier,
) {
    val maxCount = PixelQuality.particleMaxCount(qualityPreset)
    val effectiveCount = if (qualityPreset == PixelQualityPreset.Off) 0 else minOf(particleCount, maxCount)

    Box(
        modifier = modifier.fillMaxSize()
    ) {
        // Particle positions are driven by the shared scene clock in PixelWorld.
        // This composable reserves the layer and delegates drawing to the
        // particle renderer when particleCount > 0 and quality is not Off.
        if (effectiveCount > 0) {
            PixelPanel(
                modifier = Modifier.fillMaxSize(),
                shape = PixelShape.Factory.None,
                border = null
            ) { }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelCreatureContainer — hosts an interactive creature in a scene
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelCreatureContainer(
    creatureId: String,
    visible: Boolean = true,
    interactive: Boolean = true,
    onCreatureTap: (() -> Unit)? = null,
    modifier: Modifier = Modifier,
) {
    if (!visible) return

    val clickableModifier = modifier
        .clickable(enabled = interactive, onClick = {
            onCreatureTap?.invoke()
        })

    PixelPanel(
        modifier = clickableModifier
            .size(48.dp)
            .semantics {
                contentDescription = "Creature $creatureId"
            },
        shape = PixelShape.Factory.Xs,
        border = null
    ) { }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelAchievementNotification — brief celebratory feedback
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelAchievementNotification(
    visible: Boolean,
    title: String,
    detail: String? = null,
    modifier: Modifier = Modifier,
    onDismiss: (() -> Unit)? = null,
) {
    if (!visible) return

    PixelCard(
        modifier = modifier,
        shape = PixelShape.Factory.Sm,
        border = BorderStroke(2.dp, PixelColors.Brass.toColor())
    ) {
        Column(
            modifier = Modifier.padding(PixelSpacing.Sm),
            verticalArrangement = Arrangement.spacedBy(PixelSpacing.Xs)
        ) {
            Text(text = title, style = PixelTypeStyles.Heading, color = PixelColors.Parchment.toColor())
            detail?.let {
                Text(text = it, style = PixelTypeStyles.Body, color = PixelColors.TextMuted.toColor())
            }
            onDismiss?.let {
                PixelButton(onClick = it, selected = false) {
                    Text(text = "Dismiss", style = PixelTypeStyles.Label)
                }
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelTaskTimeline — quest-scroll style task progress
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelTaskTimeline(
    items: List<String>,
    completedCount: Int,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier) {
        items.forEachIndexed { index, item ->
            val completed = index < completedCount
            Row(
                modifier = Modifier.fillMaxWidth().heightIn(min = PixelSpacing.MinTouchTarget),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(PixelSpacing.Sm)
            ) {
                PixelPanel(
                    modifier = Modifier.size(20.dp),
                    shape = PixelShape.Factory.Xs,
                    border = if (completed) BorderStroke(2.dp, PixelColors.Moss.toColor()) else null
                ) { }
                Text(
                    text = item,
                    style = PixelTypeStyles.Body,
                    color = if (completed) PixelColors.Moss.toColor() else PixelColors.Parchment.toColor()
                )
            }
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelDeviceNode — original pixel-art device node for Hive/device dashboard
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelDeviceNode(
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

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelConversationBubble — chat message in a pixel-art panel
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelConversationBubble(
    text: String,
    fromAssistant: Boolean = true,
    modifier: Modifier = Modifier,
) {
    val accent = if (fromAssistant) PixelColors.Brass.toColor() else PixelColors.Sage.toColor()

    PixelCard(
        modifier = modifier,
        shape = PixelShape.Factory.Sm,
        border = BorderStroke(2.dp, accent)
    ) {
        Text(text = text, style = PixelTypeStyles.Body, color = PixelColors.Parchment.toColor())
    }
}
