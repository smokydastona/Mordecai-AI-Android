package ai.mordecai.shell.overlay

import android.content.Context
import android.graphics.PixelFormat
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.view.Gravity
import android.view.WindowManager
import android.webkit.WebView
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import ai.mordecai.shell.R
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import ai.mordecai.shell.ui.AvatarAnimationManifest
import ai.mordecai.shell.ui.AvatarAssetResolver
import ai.mordecai.shell.ui.pixel.PixelColors
import kotlin.math.max
import kotlin.math.min

class MordecaiOverlay(
    private val context: Context,
    private val onListenRequested: () -> Unit,
    private val onActionRequested: (String) -> Unit,
) {
    private val windowManager = context.getSystemService(Context.WINDOW_SERVICE) as WindowManager
    private val rootView: LinearLayout = LinearLayout(context)
    private val avatarView: android.widget.ImageView = android.widget.ImageView(context)
    private val statusTitle: TextView = TextView(context)
    private val statusBody: TextView = TextView(context)
    private val actionButton: Button = Button(context)
    private val actionsRow: LinearLayout = LinearLayout(context)
    private var attached = false
    private val spriteHandler = Handler(Looper.getMainLooper())
    private var spriteRunnable: Runnable? = null
    private val overlayWidth = max(dp(220), min(dp(320), context.resources.displayMetrics.widthPixels - dp(24)))

    private val layoutParams = WindowManager.LayoutParams(
        overlayWidth,
        WindowManager.LayoutParams.WRAP_CONTENT,
        WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
        WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
            WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or
            WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
            WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED,
        PixelFormat.TRANSLUCENT,
    ).apply {
        gravity = Gravity.TOP or Gravity.END
        x = dp(12)
        y = dp(12)
    }

    init {
        rootView.orientation = LinearLayout.VERTICAL
        rootView.setBackgroundColor(0xE610191D.toInt())
        rootView.setPadding(dp(16), dp(16), dp(16), dp(16))

        avatarView.setBackgroundColor(0x00000000)
        avatarView.scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
        avatarView.adjustViewBounds = true
        avatarView.layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(96)).apply {
            bottomMargin = dp(8)
        }

        statusTitle.setTextColor(PixelColors.Parchment)
        statusTitle.textSize = 20f
        statusTitle.setTypeface(Typeface.DEFAULT_BOLD)
        statusTitle.maxLines = 1
        statusTitle.ellipsize = TextUtils.TruncateAt.END

        statusBody.setTextColor(PixelColors.TextSecondary)
        statusBody.textSize = 15f
        statusBody.setLineSpacing(0f, 1.1f)
        statusBody.maxLines = 3
        statusBody.ellipsize = TextUtils.TruncateAt.END

        stylePixelButton(actionButton, context.getString(R.string.action_voice_command))
        actionButton.layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(48)).apply {
            topMargin = dp(8)
        }
        actionButton.setOnClickListener { onListenRequested() }

        actionsRow.orientation = LinearLayout.VERTICAL
        actionsRow.layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
            topMargin = dp(8)
        }
        listOf(
            R.string.overlay_action_back to "BACK",
            R.string.overlay_action_home to "HOME",
            R.string.overlay_action_notifications to "NOTIFICATIONS",
            R.string.overlay_action_center to "TAP_CENTER",
        ).chunked(2).forEachIndexed { rowIndex, actions ->
            val row = LinearLayout(context).apply {
                orientation = LinearLayout.HORIZONTAL
                layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
                    if (rowIndex > 0) {
                        topMargin = dp(6)
                    }
                }
            }
            actions.forEachIndexed { index, (labelId, action) ->
                val button = Button(context).apply {
                    stylePixelButton(this, context.getString(labelId))
                    layoutParams = LinearLayout.LayoutParams(0, dp(48), 1f).apply {
                        if (index > 0) {
                            marginStart = dp(6)
                        }
                    }
                    setOnClickListener { onActionRequested(action) }
                }
                row.addView(button)
            }
            actionsRow.addView(row)
        }

        rootView.addView(avatarView)
        rootView.addView(statusTitle)
        rootView.addView(statusBody)
        rootView.addView(actionButton)
        rootView.addView(actionsRow)
    }

    fun show() {
        if (attached) {
            return
        }
        windowManager.addView(rootView, layoutParams)
        attached = true
    }

    fun hide() {
        if (!attached) {
            return
        }
        spriteRunnable?.let(spriteHandler::removeCallbacks)
        spriteRunnable = null
        windowManager.removeView(rootView)
        attached = false
    }

    fun showStatus(title: String, message: String) {
        show()
        statusTitle.text = title
        statusBody.text = message
    }

    fun showReply(reply: String, emotion: String, svg: String?, profileId: String = "mordecai", displayName: String = "Mordecai") {
        show()
        statusTitle.text = "$displayName · ${emotion.replace('-', ' ')}"
        statusBody.text = reply
        renderAvatar(profileId, emotion)
    }

    private fun renderAvatar(profileId: String, emotion: String) {
        spriteRunnable?.let(spriteHandler::removeCallbacks)
        AvatarAnimationManifest.load(context)
        val count = AvatarAnimationManifest.frameCount(profileId, emotion)
        val frameDurationMs = AvatarAnimationManifest.frameDurationMs()
        val motionScale = runCatching {
            Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f)
        }.getOrDefault(1f)
        if (motionScale <= 0f) {
            avatarView.setImageBitmap(AvatarAssetResolver.loadSpriteFrame(context, profileId, emotion, 0))
            spriteRunnable = null
            return
        }
        var frame = 0
        val runnable = object : Runnable {
            override fun run() {
                avatarView.setImageBitmap(
                    AvatarAssetResolver.loadSpriteFrame(context, profileId, emotion, frame),
                )
                frame = (frame + 1) % count
                spriteHandler.postDelayed(this, frameDurationMs)
            }
        }
        spriteRunnable = runnable
        spriteHandler.post(runnable)
    }

    private fun stylePixelButton(button: Button, label: String) {
        button.text = label
        button.isAllCaps = false
        button.setTextColor(PixelColors.TextOnBrass)
        button.setContentDescription(label)
        button.minHeight = dp(48)
        button.minimumHeight = dp(48)
        button.background = GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            cornerRadius = 0f
            setColor(PixelColors.Brass)
            setStroke(dp(2), PixelColors.OutlineDefault)
        }
        button.setPadding(dp(8), 0, dp(8), 0)
    }

    private fun dp(value: Int): Int = (value * context.resources.displayMetrics.density).toInt()
}