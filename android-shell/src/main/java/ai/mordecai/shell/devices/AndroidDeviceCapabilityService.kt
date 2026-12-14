package ai.mordecai.shell.devices

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.SensorManager
import android.media.AudioManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.BatteryManager
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import androidx.core.content.ContextCompat
import android.Manifest
import android.content.pm.PackageManager
import ai.mordecai.shell.MainActivity

class AndroidDeviceCapabilityService(private val context: Context) {
    private var approvedContextForSensitiveRead = false
    enum class Risk { READ, CONTROL, SENSITIVE }

    data class DeviceCapability(
        val id: String,
        val title: String,
        val description: String,
        val risk: Risk,
        val permissionRequired: String? = null,
    )

    data class CapabilityResult(
        val ok: Boolean,
        val capability: String,
        val status: String,
        val detail: String,
        val data: Map<String, Any?> = emptyMap(),
    )

    fun catalog(): List<DeviceCapability> = listOf(
        DeviceCapability("battery.status", "Battery status", "Read battery level and charge state", Risk.READ),
        DeviceCapability("network.status", "Network status", "Read metered, Wi-Fi, cellular and internet status", Risk.READ),
        DeviceCapability("sensors.list", "Sensor inventory", "List available Android sensors", Risk.READ),
        DeviceCapability("audio.status", "Audio status", "Read ringer mode and media volume", Risk.READ),
        DeviceCapability("audio.volume", "Volume control", "Change audio volume", Risk.CONTROL, Manifest.permission.MODIFY_AUDIO_SETTINGS),
        DeviceCapability("vibrate", "Haptic feedback", "Vibrate for a bounded duration", Risk.CONTROL, Manifest.permission.VIBRATE),
        DeviceCapability("clipboard.read", "Clipboard read", "Read current clipboard text", Risk.SENSITIVE),
        DeviceCapability("clipboard.write", "Clipboard write", "Write operator-approved text to the clipboard", Risk.SENSITIVE),
        DeviceCapability("tts.speak", "Text to speech", "Speak approved text through the Android TTS engine", Risk.CONTROL),
        DeviceCapability("notification.post", "Post notification", "Post an operator-approved notification", Risk.CONTROL, Manifest.permission.POST_NOTIFICATIONS),
        DeviceCapability("storage.open_document", "Open document", "Open a user-selected SAF document", Risk.SENSITIVE),
        DeviceCapability("storage.create_document", "Create document", "Create or save a user-selected SAF document", Risk.SENSITIVE),
    )

    fun read(capabilityId: String): CapabilityResult = when (capabilityId) {
        "battery.status" -> batteryStatus()
        "network.status" -> networkStatus()
        "sensors.list" -> sensorInventory()
        "audio.status" -> audioStatus()
        else -> CapabilityResult(false, capabilityId, "blocked", "Capability is not a read-only operation")
    }

    private fun batteryStatus(): CapabilityResult {
        val intent = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = intent?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = intent?.getIntExtra(BatteryManager.EXTRA_SCALE, -1) ?: -1
        val percent = if (level >= 0 && scale > 0) (level * 100 / scale) else -1
        val status = intent?.getIntExtra(BatteryManager.EXTRA_STATUS, BatteryManager.BATTERY_STATUS_UNKNOWN)
            ?: BatteryManager.BATTERY_STATUS_UNKNOWN
        val charging = status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL
        return CapabilityResult(true, "battery.status", "verified", "Battery state read", mapOf("percent" to percent, "charging" to charging))
    }

    private fun networkStatus(): CapabilityResult {
        val connectivity = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val network = connectivity.activeNetwork
        val capabilities = connectivity.getNetworkCapabilities(network)
        val data = mapOf(
            "connected" to (network != null),
            "internet" to (capabilities?.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) == true),
            "validated" to (capabilities?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) == true),
            "metered" to connectivity.isActiveNetworkMetered,
            "wifi" to (capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true),
            "cellular" to (capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) == true),
        )
        return CapabilityResult(true, "network.status", "verified", "Network state read", data)
    }

    private fun sensorInventory(): CapabilityResult {
        val manager = context.getSystemService(Context.SENSOR_SERVICE) as SensorManager
        val sensors = manager.getSensorList(android.hardware.Sensor.TYPE_ALL).map { sensor ->
            mapOf("name" to sensor.name, "vendor" to sensor.vendor, "type" to sensor.type, "power" to sensor.power)
        }
        return CapabilityResult(true, "sensors.list", "verified", "Sensor inventory read", mapOf("count" to sensors.size, "sensors" to sensors))
    }

    private fun audioStatus(): CapabilityResult {
        val audio = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
        val data = mapOf(
            "ringer_mode" to audio.ringerMode,
            "music_volume" to audio.getStreamVolume(AudioManager.STREAM_MUSIC),
            "music_max" to audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC),
            "notification_volume" to audio.getStreamVolume(AudioManager.STREAM_NOTIFICATION),
        )
        return CapabilityResult(true, "audio.status", "verified", "Audio state read", data)
    }

    fun control(capabilityId: String, approved: Boolean, arguments: Map<String, Any?> = emptyMap(), onSpeak: ((String) -> Boolean)? = null): CapabilityResult {
        val descriptor = catalog().firstOrNull { it.id == capabilityId }
            ?: return CapabilityResult(false, capabilityId, "blocked", "Unknown device capability")

        if (descriptor.risk != Risk.READ && !approved) {
            return CapabilityResult(false, capabilityId, "approval_required", "Operator approval required for $capabilityId")
        }
        if (descriptor.permissionRequired != null && ContextCompat.checkSelfPermission(context, descriptor.permissionRequired) != PackageManager.PERMISSION_GRANTED) {
            return CapabilityResult(false, capabilityId, "blocked", "Android permission not granted: ${descriptor.permissionRequired}")
        }

        if (capabilityId == "clipboard.read") {
            approvedContextForSensitiveRead = approved
        }

        return when (capabilityId) {
            "audio.volume" -> setVolume(arguments)
            "vibrate" -> vibrate(arguments)
            "clipboard.read" -> readClipboard()
            "clipboard.write" -> writeClipboard(arguments)
            "tts.speak" -> speak(arguments, onSpeak)
            "notification.post" -> postNotification(arguments)
            else -> CapabilityResult(false, capabilityId, "blocked", "Capability is not a supported control operation")
        }
    }

    private fun setVolume(arguments: Map<String, Any?>): CapabilityResult {
        val level = (arguments["level"] as? Number)?.toInt()?.coerceAtLeast(0) ?: return CapabilityResult(false, "audio.volume", "error", "level is required")
        val audio = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
        val max = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        audio.setStreamVolume(AudioManager.STREAM_MUSIC, level.coerceAtMost(max), 0)
        return CapabilityResult(true, "audio.volume", "verified", "Music volume changed", mapOf("level" to level.coerceAtMost(max)))
    }

    private fun vibrate(arguments: Map<String, Any?>): CapabilityResult {
        val duration = (arguments["duration_ms"] as? Number)?.toLong()?.coerceIn(1L, 5000L) ?: 100L
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            val vibrator = context.getSystemService(VibratorManager::class.java).defaultVibrator
            vibrator.vibrate(VibrationEffect.createOneShot(duration, VibrationEffect.DEFAULT_AMPLITUDE))
        } else {
            @Suppress("DEPRECATION")
            val vibrator = context.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
            vibrator.vibrate(duration)
        }
        return CapabilityResult(true, "vibrate", "verified", "Haptic feedback executed", mapOf("duration_ms" to duration))
    }

    private fun readClipboard(): CapabilityResult {
        if (!approvedContextForSensitiveRead) {
            return CapabilityResult(false, "clipboard.read", "blocked", "Clipboard read requires an explicit sensitive-read context")
        }
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val text = clipboard.primaryClip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.text?.toString()
        approvedContextForSensitiveRead = false
        return CapabilityResult(true, "clipboard.read", "verified", "Clipboard read", mapOf("text_present" to !text.isNullOrEmpty()))
    }

    private fun writeClipboard(arguments: Map<String, Any?>): CapabilityResult {
        val text = arguments["text"] as? String ?: return CapabilityResult(false, "clipboard.write", "error", "text is required")
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        clipboard.setPrimaryClip(ClipData.newPlainText("Mordecai", text))
        return CapabilityResult(true, "clipboard.write", "verified", "Clipboard text written", mapOf("length" to text.length))
    }

    private fun speak(arguments: Map<String, Any?>, onSpeak: ((String) -> Boolean)?): CapabilityResult {
        val text = arguments["text"] as? String ?: return CapabilityResult(false, "tts.speak", "error", "text is required")
        val accepted = onSpeak?.invoke(text) ?: false
        return CapabilityResult(accepted, "tts.speak", if (accepted) "verified" else "failed", if (accepted) "Speech requested" else "TTS engine unavailable")
    }

    private fun postNotification(arguments: Map<String, Any?>): CapabilityResult {
        val title = arguments["title"] as? String ?: "Mordecai"
        val text = arguments["text"] as? String ?: ""
        val intent = Intent(context, MainActivity::class.java)
        val pending = android.app.PendingIntent.getActivity(context, 0, intent, android.app.PendingIntent.FLAG_UPDATE_CURRENT or android.app.PendingIntent.FLAG_IMMUTABLE)
        val notification = androidx.core.app.NotificationCompat.Builder(context, "mordecai-shell")
            .setSmallIcon(android.R.drawable.stat_notify_chat)
            .setContentTitle(title.take(200))
            .setContentText(text.take(1000))
            .setContentIntent(pending)
            .setAutoCancel(true)
            .build()
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as android.app.NotificationManager
        manager.notify((System.currentTimeMillis() and Int.MAX_VALUE.toLong()).toInt(), notification)
        return CapabilityResult(true, "notification.post", "verified", "Notification posted")
    }

    companion object {
        fun channelExists(context: Context): Boolean {
            val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as android.app.NotificationManager
            return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                manager.getNotificationChannel("mordecai-shell") != null
            } else true
        }
    }
}
