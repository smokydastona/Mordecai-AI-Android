package ai.mordecai.shell.runtime

import android.content.Context
import android.content.pm.PackageManager
import android.os.Build

class RuntimeCompatibility private constructor(
    val abiSupport: AbiSupport,
    val nativeBackendAvailable: Boolean,
    val termuxAvailable: Boolean,
) {
    enum class AbiSupport { SUPPORTED, UNSUPPORTED, UNKNOWN }

    data class Report(
        val abiSupport: AbiSupport,
        val nativeBackendAvailable: Boolean,
        val termuxAvailable: Boolean,
        val supported: Boolean,
        val detail: String,
    )

    fun report(): Report {
        val detail = when {
            !nativeBackendAvailable && !termuxAvailable ->
                "No packaged Android backend is present and Termux is unavailable."
            !nativeBackendAvailable ->
                "No packaged native CPython backend is present; Termux is available as the compatibility fallback."
            abiSupport == AbiSupport.UNSUPPORTED ->
                "A native backend is present, but this device ABI is not covered."
            else -> "Device compatibility prerequisites have been found."
        }
        return Report(
            abiSupport = abiSupport,
            nativeBackendAvailable = nativeBackendAvailable,
            termuxAvailable = termuxAvailable,
            supported = nativeBackendAvailable && abiSupport != AbiSupport.UNSUPPORTED,
            detail = detail,
        )
    }

    companion object {
        fun create(context: Context, nativeBackendAvailable: Boolean = false): RuntimeCompatibility {
            val supportedAbis = Build.SUPPORTED_ABIS.toSet()
            val abiSupport = if (supportedAbis.any { it == "arm64-v8a" || it == "x86_64" }) {
                AbiSupport.SUPPORTED
            } else if (supportedAbis.isEmpty()) AbiSupport.UNKNOWN else AbiSupport.UNSUPPORTED

            val termuxAvailable = try {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    context.packageManager.getPackageInfo("com.termux", PackageManager.PackageInfoFlags.of(0))
                } else {
                    @Suppress("DEPRECATION")
                    context.packageManager.getPackageInfo("com.termux", 0)
                }
                true
            } catch (_: Exception) {
                false
            }
            return RuntimeCompatibility(abiSupport, nativeBackendAvailable, termuxAvailable)
        }

        fun forTests(
            abiSupport: AbiSupport,
            nativeBackendAvailable: Boolean,
            termuxAvailable: Boolean,
        ) = RuntimeCompatibility(abiSupport, nativeBackendAvailable, termuxAvailable)
    }
}
