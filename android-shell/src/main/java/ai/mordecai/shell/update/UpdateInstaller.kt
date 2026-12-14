package ai.mordecai.shell.update

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.content.pm.PackageInstaller
import java.io.File

class UpdateInstaller(private val context: Context) {
    fun canRequestInstall(): Boolean = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        context.packageManager.canRequestPackageInstalls()
    } else {
        true
    }

    fun openInstallPermissionSettings() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            context.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES).apply {
                data = Uri.parse("package:${context.packageName}")
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            })
        }
    }

    fun startConfirmation(apk: File, manifest: ReleaseManifest): Result {
        val installer = context.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        params.setAppPackageName(context.packageName)
        val sessionId = try {
            installer.createSession(params)
        } catch (error: Exception) {
            return Result.Failed(error.message ?: "could not create package session")
        }

        try {
            installer.openSession(sessionId).use { session ->
                apk.inputStream().use { input ->
                    session.openWrite("mordecai-update-$sessionId.apk", 0, apk.length()).use { output ->
                        input.copyTo(output)
                        session.fsync(output)
                    }
                }
                val intent = Intent(context, UpdateInstallReceiver::class.java).apply {
                    action = UpdateInstallReceiver.ACTION
                    putExtra(UpdateInstallReceiver.EXTRA_SESSION_ID, sessionId)
                    putExtra(UpdateInstallReceiver.EXTRA_FROM_VERSION_CODE, context.packageManager.getPackageInfo(context.packageName, 0).longVersionCodeSafe())
                    putExtra(UpdateInstallReceiver.EXTRA_TO_VERSION_CODE, manifest.versionCode)
                }
                val pendingIntent = PendingIntent.getBroadcast(
                    context,
                    sessionId,
                    intent,
                    PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE,
                )
                session.commit(pendingIntent.intentSender)
            }
        } catch (error: Exception) {
            try {
                installer.abandonSession(sessionId)
            } catch (_: Exception) {
                // The package session is already gone or cannot be abandoned.
            }
            return Result.Failed(error.message ?: "could not confirm APK update")
        }
        return Result.Pending(sessionId)
    }

    sealed class Result {
        data class Pending(val sessionId: Int) : Result()
        data class Failed(val reason: String) : Result()
    }
}

class UpdateInstallReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val sessionId = intent.getIntExtra(EXTRA_SESSION_ID, -1)
        val status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)
        val message = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE)
        val history = UpdateHistoryStore(context)
        val recovery = UpdateRecoveryManager(context)
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            @Suppress("DEPRECATION")
            val confirmation = intent.getParcelableExtra<Intent>("android.intent.extra.INTENT")
            if (confirmation != null) {
                context.startActivity(confirmation.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                history.record(UpdateHistoryStore.Entry(
                    timestampUtc = System.currentTimeMillis(),
                    fromVersionCode = intent.getLongExtra(EXTRA_FROM_VERSION_CODE, -1),
                    toVersionCode = intent.getLongExtra(EXTRA_TO_VERSION_CODE, -1),
                    status = "confirmation_pending",
                    detail = "PackageInstaller user confirmation is required",
                ))
            }
            return
        }
        if (status == PackageInstaller.STATUS_SUCCESS) {
            history.record(UpdateHistoryStore.Entry(
                timestampUtc = System.currentTimeMillis(),
                fromVersionCode = intent.getLongExtra(EXTRA_FROM_VERSION_CODE, -1),
                toVersionCode = intent.getLongExtra(EXTRA_TO_VERSION_CODE, -1),
                status = "installed",
                detail = "PackageInstaller session $sessionId completed",
            ))
            recovery.markInstalled()
        } else {
            val label = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, -1)
            history.record(UpdateHistoryStore.Entry(
                timestampUtc = System.currentTimeMillis(),
                fromVersionCode = intent.getLongExtra(EXTRA_FROM_VERSION_CODE, -1),
                toVersionCode = intent.getLongExtra(EXTRA_TO_VERSION_CODE, -1),
                status = "failed",
                detail = "PackageInstaller status=$label: ${message ?: "unknown"}",
            ))
            recovery.markFailed(message ?: "PackageInstaller update failed")
        }
    }

    companion object {
        const val ACTION = "ai.mordecai.shell.action.UPDATE_INSTALL"
        const val EXTRA_SESSION_ID = "session_id"
        const val EXTRA_FROM_VERSION_CODE = "from_version_code"
        const val EXTRA_TO_VERSION_CODE = "to_version_code"
    }
}

private fun android.content.pm.PackageInfo.longVersionCodeSafe(): Long {
    return if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.P) {
        longVersionCode
    } else {
        @Suppress("DEPRECATION")
        versionCode.toLong()
    }
}
