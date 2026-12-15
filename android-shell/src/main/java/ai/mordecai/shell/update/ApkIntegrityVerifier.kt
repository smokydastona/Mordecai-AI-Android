package ai.mordecai.shell.update

import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import java.io.File
import java.io.InputStream
import java.security.MessageDigest

class ApkIntegrityVerifier(private val context: Context) {
    sealed class Result {
        data object Valid : Result()
        data class Invalid(val reason: String) : Result()
    }

    fun verify(apk: File, manifest: ReleaseManifest): Result {
        if (manifest.packageName != context.packageName) {
            return Result.Invalid("release package name is not this application")
        }
        val sha = sha256(apk)

        val flags = PackageManager.GET_SIGNING_CERTIFICATES
        val info = context.packageManager.getPackageArchiveInfo(apk.absolutePath, flags)
            ?: return Result.Invalid("APK package metadata unavailable")
        val packageName = info.packageName

        val code = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            info.longVersionCode
        } else {
            @Suppress("DEPRECATION")
            info.versionCode.toLong()
        }

        val certSha = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val signingInfo = info.signingInfo
                ?: return Result.Invalid("signing certificate unavailable")
            val signerCertificates = signingInfo.apkContentsSigners
            if (signerCertificates.size != 1) {
                return Result.Invalid("APK must contain exactly one signing certificate")
            }
            signerCertificates[0].toByteArray()
        } else {
            @Suppress("DEPRECATION")
            val signatures = info.signatures
                ?: return Result.Invalid("signing certificate unavailable")
            if (signatures.size != 1) {
                return Result.Invalid("APK must contain exactly one signing certificate")
            }
            signatures[0].toByteArray()
        }.let { certBytes ->
            MessageDigest.getInstance("SHA-256").digest(certBytes).joinToString("") {
            "%02x".format(it.toInt() and 0xff)
            }
        }
        val mismatch = manifest.mismatchFor(sha, packageName, code, info.versionName ?: "", certSha)
        if (mismatch != null) return Result.Invalid(mismatch)
        return Result.Valid
    }

    companion object {
        fun sha256(file: File): String {
            val digest = MessageDigest.getInstance("SHA-256")
            file.inputStream().use { input -> update(digest, input) }
            return digest.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
        }

        private fun update(digest: MessageDigest, input: InputStream) {
            val buffer = ByteArray(8192)
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                digest.update(buffer, 0, read)
            }
        }
    }
}
