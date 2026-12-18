package ai.mordecai.shell.runtime

import java.net.HttpURLConnection
import java.net.URL

open class RuntimeSupervisor(
    private val healthUrl: String,
    private val storage: RuntimeStorage,
) {
    data class Health(val reachable: Boolean, val statusCode: Int?, val detail: String)

    open fun checkHealth(timeoutMillis: Int = 5_000): Health {
        return try {
            val url = URL(healthUrl)
            if (url.protocol !in setOf("http", "https") || url.host !in setOf("127.0.0.1", "localhost")) {
                return Health(false, null, "health endpoint is not loopback")
            }
            val connection = url.openConnection() as HttpURLConnection
            connection.instanceFollowRedirects = false
            connection.connectTimeout = timeoutMillis
            connection.readTimeout = timeoutMillis
            val code = connection.responseCode
            connection.disconnect()
            val ok = code in 200..299
            Health(ok, code, if (ok) "health endpoint reachable" else "health endpoint returned HTTP $code")
        } catch (error: Exception) {
            val detail = error.message ?: "health check interrupted"
            storage.recordDiagnostics("health check failed: $detail")
            Health(false, null, detail)
        }
    }

    open fun recover(startAction: () -> Boolean, stopAction: () -> Unit = {}): Boolean {
        stopAction()
        return try {
            if (!startAction()) {
                storage.recordDiagnostics("runtime recovery start action failed")
                false
            } else {
                val health = checkHealth()
                if (!health.reachable) storage.recordDiagnostics("runtime recovery health check failed: ${health.detail}")
                health.reachable
            }
        } catch (error: Exception) {
            storage.recordDiagnostics("runtime recovery exception: ${error.message ?: error::class.java.name}")
            false
        }
    }
}
