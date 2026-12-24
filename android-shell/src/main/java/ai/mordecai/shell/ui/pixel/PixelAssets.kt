package ai.mordecai.shell.ui.pixel

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.collection.LruCache

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Cached decoded pixel assets
// Avoids repeated bitmap allocation during recomposition. Decoded once and
// reused across frames.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object PixelAssets {
    private val bitmapCache = LruCache<String, Bitmap>(64)

    /**
     * Decode and cache a bitmap from the given asset path. Returns null when
     * the asset is missing so callers can degrade gracefully.
     */
    fun getBitmap(context: Context, assetPath: String): Bitmap? {
        val cached = bitmapCache.get(assetPath)
        if (cached != null) return cached

        return context.assets.open(assetPath).use { input ->
            BitmapFactory.decodeStream(input).also { bitmap ->
                if (bitmap != null) {
                    bitmapCache.put(assetPath, bitmap)
                }
            }
        }
    }

    fun getImageBitmap(context: Context, assetPath: String): ImageBitmap? {
        return getBitmap(context, assetPath)?.asImageBitmap()
    }

    fun clearCache() {
        bitmapCache.evictAll()
    }
}
