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
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import ai.mordecai.shell.ui.pixel.PixelButton
import ai.mordecai.shell.ui.pixel.PixelCard
import ai.mordecai.shell.ui.pixel.PixelStrokes
import ai.mordecai.shell.ui.pixel.PixelTypeStyles
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.collection.LruCache
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import org.json.JSONObject

internal val avatarSheetCache = object : LruCache<String, Bitmap>(24) {}
internal val avatarFrameCache = object : LruCache<String, Bitmap>(96) {}
internal val avatarBitmapCache = object : LruCache<String, Bitmap>(24) {}

private const val DEFAULT_FRAME_DURATION_MS = 120L
private const val MIN_FRAME_DURATION_MS = 50L

val ALL_EXPRESSIONS = listOf(
    "neutral", "happy", "thinking", "focus", "concerned", "intrigued",
    "surprised", "laughing", "proud", "sleep", "unimpressed", "wise-smirk",
)

/**
 * Authoritative animation manifest consumed from `sprite-manifest.json`.
 *
 * The manifest (produced by scripts/generate_avatar_sprites.py) is the single
 * source of truth for frame counts, dimensions, sheet layout and hashing.
 * The renderer never hardcodes per-expression frame counts.
 */
object AvatarAnimationManifest {
    data class ExpressionInfo(
        val frames: Int,
        val frameSize: Int,
        val sheetWidth: Int,
        val path: String,
        val sha256: String?,
    )

    data class ProfileInfo(
        val expressions: Map<String, ExpressionInfo>,
    )

    private var profiles: Map<String, ProfileInfo> = emptyMap()
    private var loaded = false
    private var frameSize = 256
    private var framesPerExpression = 16
    private var frameDurationMs = DEFAULT_FRAME_DURATION_MS

    fun load(context: Context) {
        if (loaded) return
        try {
            val json = context.assets.open("sprite-manifest.json").bufferedReader().use { it.readText() }
            parseJson(json)
        } catch (_: Exception) {
            // Manifest unreadable or missing; defaults remain in effect
        }
    }

    fun parseJson(json: String) {
        val root = JSONObject(json)
        frameSize = root.optInt("frame_size", 256)
        framesPerExpression = root.optInt("frames_per_expression", 16)
        frameDurationMs = root.optLong("frame_duration_ms", DEFAULT_FRAME_DURATION_MS).coerceAtLeast(MIN_FRAME_DURATION_MS)
        val profilesRoot = root.optJSONObject("profiles")
        if (profilesRoot == null) {
            profiles = emptyMap()
            loaded = true
            return
        }
        val map = mutableMapOf<String, ProfileInfo>()
        for (profile in setOf("mordecai", "morticia")) {
            val profileRoot = profilesRoot.optJSONObject(profile) ?: continue
            val expressions = mutableMapOf<String, ExpressionInfo>()
            for (expression in ALL_EXPRESSIONS) {
                val entry = profileRoot.optJSONObject(expression) ?: continue
                expressions[expression] = ExpressionInfo(
                    frames = entry.optInt("frames", framesPerExpression),
                    frameSize = entry.optInt("frame_size", frameSize),
                    sheetWidth = entry.optInt("frames", 16) * frameSize,
                    path = entry.optString("path", "avatar/sprites/$profile/$expression.png"),
                    sha256 = if (entry.has("sha256")) {
                        entry.optString("sha256")
                    } else {
                        null
                    },
                )
            }
            map[profile] = ProfileInfo(expressions)
        }
        profiles = map
        loaded = true
    }

    fun frameCount(profileId: String, expressionId: String): Int {
        val safeProfile = if (profileId == "morticia") "morticia" else "mordecai"
        val safeExpression = validExpression(expressionId)
        return profiles[safeProfile]?.expressions?.get(safeExpression)?.frames
            ?: framesPerExpression
    }

    fun frameSize(): Int = frameSize

    fun frameDurationMs(): Long = frameDurationMs

    fun sheetPath(profileId: String, expressionId: String): String {
        val safeProfile = if (profileId == "morticia") "morticia" else "mordecai"
        val safeExpression = validExpression(expressionId)
        return profiles[safeProfile]?.expressions?.get(safeExpression)?.path
            ?: "sprites/$safeProfile/$safeExpression.png"
    }

    fun validExpression(expressionId: String): String {
        return if (expressionId in ALL_EXPRESSIONS) expressionId else "neutral"
    }

    fun isLoaded(): Boolean = loaded

    fun reset() {
        loaded = false
        profiles = emptyMap()
        frameSize = 256
        framesPerExpression = 16
        frameDurationMs = DEFAULT_FRAME_DURATION_MS
    }
}

/**
 * Maps real assistant states to avatar expressions.
 *
 * The backend already supplies `current_emotion`, but the state is used as a
 * safety net so that error/warning states can never surface a success
 * expression and so the avatar still reacts when the backend omits emotion.
 */
fun expressionForAssistantState(state: String): String = when (state) {
    "listening", "thinking" -> "thinking"
    "working" -> "focus"
    "responding" -> "neutral"
    "success" -> "proud"
    "warning", "error" -> "concerned"
    else -> "neutral"
}

/**
 * Resolves the expression to render, prioritising the backend-supplied
 * emotion while guaranteeing error/warning states are never masked as
 * positive expressions.
 */
fun resolveExpression(
    backendEmotion: String?,
    assistantState: String?,
): String {
    val state = assistantState ?: "idle"
    if (state == "error" || state == "warning") return expressionForAssistantState(state)
    val emotion = backendEmotion?.takeIf { it.isNotBlank() && it != "neutral" }
    return emotion ?: expressionForAssistantState(state)
}

object AvatarAssetResolver {
    val spriteFrameCounts: Map<String, Int>
        get() = ALL_EXPRESSIONS.associateWith { expr ->
            AvatarAnimationManifest.frameCount("mordecai", expr)
        }

    fun expressionPath(profileId: String, expressionId: String): String {
        val safeProfile = if (profileId == "morticia") "morticia" else "mordecai"
        val safeExpression = AvatarAnimationManifest.validExpression(expressionId)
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

    fun loadSpriteFrame(
        context: Context,
        profileId: String,
        expressionId: String,
        frame: Int,
    ): Bitmap? {
        AvatarAnimationManifest.load(context)
        val safeProfile = if (profileId == "morticia") "morticia" else "mordecai"
        val safeExpression = AvatarAnimationManifest.validExpression(expressionId)
        val count = AvatarAnimationManifest.frameCount(safeProfile, safeExpression)
        val safeFrame = frame.coerceIn(0, count - 1)
        val key = "$safeProfile/$safeExpression/$safeFrame"

        avatarFrameCache[key]?.let { return it }

        val candidatePaths = listOf(
            AvatarAnimationManifest.sheetPath(safeProfile, safeExpression),
            "sprites/$safeProfile/$safeExpression.png",
            "avatar/sprites/$safeProfile/$safeExpression.png",
        )

        var sheet: Bitmap? = null
        for (sheetPath in candidatePaths) {
            sheet = avatarSheetCache[sheetPath]
            if (sheet != null) break
            sheet = try {
                context.assets.open(sheetPath).use { stream ->
                    BitmapFactory.decodeStream(stream)
                }
            } catch (_: Exception) {
                null
            }
            if (sheet != null) {
                avatarSheetCache.put(sheetPath, sheet)
                break
            }
        }

        if (sheet == null) {
            return load(context, safeProfile, safeExpression)
        }
        val frameSize = sheet.height.coerceAtLeast(1)
        if (sheet.width < frameSize * (safeFrame + 1)) {
            return load(context, safeProfile, safeExpression)
        }
        return try {
            val cropped = Bitmap.createBitmap(sheet, safeFrame * frameSize, 0, frameSize, frameSize)
            avatarFrameCache.put(key, cropped)
            cropped
        } catch (_: Exception) {
            load(context, safeProfile, safeExpression)
        }
    }

    fun clearCaches() {
        avatarSheetCache.evictAll()
        avatarFrameCache.evictAll()
        avatarBitmapCache.evictAll()
    }
}

/**
 * Renders an animating avatar from the manifest-driven sprite sheets.
 *
 * - Expression-aware playback driven by `expressionId`.
 * - Smooth crossfade transitions between expressions (AnimatedContent).
 * - Natural looping via manifest frame count and timing.
 * - Respects the system animator duration scale (reduced motion).
 * - Pauses automatically when the composition is disposed (LaunchedEffect).
 * - Memory-conscious sheet + frame bitmap caching with frame reuse.
 * - Graceful fallback to single-frame portrait when a sheet is missing.
 */
@Composable
fun AssistantAvatar(
    profileId: String,
    expressionId: String,
    sizeDp: Int = 56,
    contentDescription: String? = null,
) {
    val context = LocalContext.current
    val animationScale = remember {
        runCatching {
            Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f)
        }.getOrDefault(1f)
    }

    AvatarAnimationManifest.load(context)
    val frameCount = AvatarAnimationManifest.frameCount(profileId, expressionId)
    val frameDuration = coerceFrameDuration(animationScale, AvatarAnimationManifest.frameDurationMs())

    var frameIndex by remember(profileId, expressionId) { mutableStateOf(0) }

    // Loop animation while visible; pauses automatically when the composition leaves
    LaunchedEffect(profileId, expressionId, animationScale, frameCount) {
        frameIndex = 0
        if (animationScale <= 0f) return@LaunchedEffect
        while (isActive) {
            delay(frameDuration)
            frameIndex = (frameIndex + 1) % frameCount
        }
    }

    AnimatedContent(
        targetState = expressionId,
        transitionSpec = {
            if (animationScale <= 0f) {
                fadeIn(tween(0)) togetherWith fadeOut(tween(0))
            } else {
                fadeIn(tween(180)) togetherWith fadeOut(tween(180))
            }
        },
        label = "assistant-avatar-expression",
    ) { renderedExpression ->
        val bitmap = remember(renderedExpression, frameIndex, animationScale) {
            if (animationScale <= 0f) {
                AvatarAssetResolver.load(context, profileId, renderedExpression)
            } else {
                AvatarAssetResolver.loadSpriteFrame(context, profileId, renderedExpression, frameIndex)
            }
        }
        if (bitmap != null) {
            Image(
                bitmap = bitmap.asImageBitmap(),
                contentDescription = contentDescription,
                modifier = Modifier.size(sizeDp.dp),
            )
        } else {
            PixelCard(
                modifier = Modifier.size(sizeDp.dp),
                border = PixelStrokes.Hairline,
            ) {}
        }
    }
}

private fun coerceFrameDuration(animationScale: Float, baseDurationMs: Long): Long {
    val scaled = (baseDurationMs / animationScale.coerceAtLeast(0.1f)).toLong()
    return scaled.coerceAtLeast(MIN_FRAME_DURATION_MS)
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
            PixelCard(
                modifier = Modifier.widthIn(max = 170.dp).weight(1f),
                border = if (active) PixelStrokes.Focus else PixelStrokes.Hairline,
            ) {
                Column(
                    modifier = Modifier.padding(8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    AssistantAvatar(profileId, "neutral", 72, "$name neutral portrait")
                    Text(name, style = PixelTypeStyles.Section)
                    Text(description, style = PixelTypeStyles.Body)
                    Text(if (active) "Active" else "Select", style = PixelTypeStyles.Caption)
                    PixelButton(onClick = { onSelect(profileId) }, enabled = !active) {
                        Text(if (active) "Selected" else "Use")
                    }
                }
            }
        }
    }
}

@Composable
fun ChatAssistantHeader(
    profileId: String,
    expressionId: String,
    state: String,
) {
    val effectiveExpression = remember(expressionId, state) {
        resolveExpression(
            backendEmotion = expressionId.takeIf { it.isNotBlank() },
            assistantState = state.takeIf { it.isNotBlank() },
        )
    }

    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        AssistantAvatar(profileId, effectiveExpression, 40, "$effectiveExpression avatar")
        Column(modifier = Modifier.weight(1f)) {
            Text(if (profileId == "morticia") "Morticia" else "Mordecai", style = MaterialTheme.typography.labelLarge)
            Text("Activity: $state · $effectiveExpression", style = MaterialTheme.typography.bodySmall)
        }
    }
}
