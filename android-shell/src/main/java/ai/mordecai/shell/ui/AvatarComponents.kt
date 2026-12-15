package ai.mordecai.shell.ui

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.provider.Settings
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.BorderStroke
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.collection.LruCache

private val avatarBitmapCache = object : LruCache<String, Bitmap>(12) {}

object AvatarAssetResolver {
    fun expressionPath(profileId: String, expressionId: String): String {
        val safeProfile = if (profileId == "morticia") "morticia" else "mordecai"
        val safeExpression = expressionId.takeIf {
            it in setOf(
                "neutral", "happy", "thinking", "focus", "concerned",
                "intrigued", "surprised", "laughing", "proud", "sleep",
                "unimpressed", "wise-smirk",
            )
        } ?: "neutral"
        return "avatar/$safeProfile/$safeExpression.png"
    }

    fun load(context: Context, profileId: String, expressionId: String): Bitmap? {
        val assetPath = expressionPath(profileId, expressionId)
        avatarBitmapCache[assetPath]?.let { return it }
        return try {
            context.assets.open(assetPath).use { stream ->
                val bitmap = BitmapFactory.decodeStream(stream)
                if (bitmap != null) avatarBitmapCache.put(assetPath, bitmap)
                bitmap
            }
        } catch (_: Exception) {
            if (profileId != "mordecai") load(context, "mordecai", "neutral") else null
        }
    }
}

@Composable
fun AssistantAvatar(
    profileId: String,
    expressionId: String,
    sizeDp: Int = 56,
    contentDescription: String? = null,
) {
    val context = LocalContext.current
    val bitmap = remember(profileId, expressionId) {
        AvatarAssetResolver.load(context, profileId, expressionId)
    }
    val animationScale = remember {
        runCatching {
            Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f)
        }.getOrDefault(1f)
    }
    AnimatedContent(
        targetState = bitmap,
        transitionSpec = {
            if (animationScale <= 0f) fadeIn(tween(0)) togetherWith fadeOut(tween(0))
            else fadeIn(tween(220)) togetherWith fadeOut(tween(220))
        },
        label = "assistant-avatar-expression",
    ) { image ->
        if (image != null) {
            Image(
                bitmap = image.asImageBitmap(),
                contentDescription = contentDescription,
                modifier = Modifier.size(sizeDp.dp),
            )
        } else {
            Card(
                modifier = Modifier.size(sizeDp.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
            ) {}
        }
    }
}

@Composable
fun AvatarProfileSelector(
    activeProfileId: String,
    profiles: org.json.JSONArray,
    onSelect: (String) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        val profileIds = listOf("mordecai", "morticia")
        profileIds.forEach { profileId ->
            val profile = (0 until profiles.length())
                .mapNotNull { profiles.optJSONObject(it) }
                .firstOrNull { it.optString("profile_id") == profileId }
            val name = if (profileId == "mordecai") "Mordecai" else "Morticia"
            val description = if (profileId == "mordecai") {
                "Elderly male coding assistant"
            } else {
                "Elderly female New York counterpart"
            }
            val active = activeProfileId == profileId
            Card(
                modifier = Modifier.widthIn(max = 170.dp).weight(1f),
                border = if (active) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else null,
            ) {
                Column(
                    modifier = Modifier.padding(8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    AssistantAvatar(profileId, "neutral", 72, "$name neutral portrait")
                    Text(name, style = MaterialTheme.typography.titleSmall)
                    Text(description, style = MaterialTheme.typography.bodySmall)
                    Text(if (active) "Active" else "Select", style = MaterialTheme.typography.labelSmall)
                    TextButton(onClick = { onSelect(profileId) }, enabled = !active) {
                        Text(if (active) "Selected" else "Use")
                    }
                }
            }
        }
    }
}

@Composable
fun ChatAssistantHeader(profileId: String, expressionId: String, state: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        AssistantAvatar(profileId, expressionId, 40)
        Column(modifier = Modifier.weight(1f)) {
            Text(if (profileId == "morticia") "Morticia" else "Mordecai", style = MaterialTheme.typography.labelLarge)
            Text("Activity: $state · $expressionId", style = MaterialTheme.typography.bodySmall)
        }
    }
}
