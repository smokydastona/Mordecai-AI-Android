package ai.mordecai.shell.pairing

import android.content.Context
import android.graphics.Bitmap
import androidx.core.util.PatternsCompat
import com.google.zxing.BarcodeFormat
import com.google.zxing.MultiFormatWriter
import com.google.zxing.common.BitMatrix
import com.google.zxing.qrcode.decoder.ErrorCorrectionLevel
import com.journeyapps.barcodescanner.BarcodeEncoder
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import javax.net.ssl.HttpsURLConnection

class DevicePairingManager(context: Context) {
    data class PairingResult(val ok: Boolean, val deviceId: String?, val token: String?, val detail: String)

    private val prefs = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun validateBaseUrl(raw: String): String {
        val normalized = raw.trim().trimEnd('/')
        val uri = URI(normalized)
        if (uri.scheme == "http") {
            if (uri.host !in setOf("127.0.0.1", "localhost", "::1")) {
                throw SecurityException("Plain HTTP is allowed only for loopback paired devices")
            }
        } else if (uri.scheme != "https") {
            throw SecurityException("Device pairing requires HTTPS or loopback HTTP")
        }
        if (uri.userInfo != null || uri.query != null || uri.fragment != null) {
            throw SecurityException("Device address must not contain credentials, query or fragment")
        }
        return normalized
    }

    fun pairingQrPayload(baseUrl: String, pairingSecret: String): String =
        "mordecai-device://${validateBaseUrl(baseUrl).removePrefix("https://").removePrefix("http://")}?pairing_secret=${pairingSecret}"

    fun createQr(payload: String, size: Int = 768): Bitmap {
        val hints = mapOf(com.google.zxing.EncodeHintType.ERROR_CORRECTION to ErrorCorrectionLevel.M)
        val matrix: BitMatrix = MultiFormatWriter().encode(payload, BarcodeFormat.QR_CODE, size, size, hints)
        return BarcodeEncoder().createBitmap(matrix)
    }

    fun challengeResponse(clientId: String, challenge: String, pairingSecret: String): String {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(pairingSecret.toByteArray(Charsets.UTF_8), "HmacSHA256"))
        return mac.doFinal("$clientId.$challenge".toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it) }
    }

    suspend fun pair(baseUrl: String, clientId: String, pairingSecret: String): PairingResult {
        val url = validateBaseUrl(baseUrl)
        val challengePayload = postJson("$url/api/v1/device/pair/request", JSONObject().put("client_id", clientId))
        val challenge = challengePayload.optString("challenge")
        if (challenge.isBlank()) return PairingResult(false, null, null, "Pairing challenge was not returned")

        val response = challengeResponse(clientId, challenge, pairingSecret)
        val approved = postJson("$url/api/v1/device/pair/response", JSONObject()
            .put("client_id", clientId)
            .put("challenge", challenge)
            .put("response", response))
        if (approved.optString("status") != "approved") {
            return PairingResult(false, null, null, approved.optString("detail").ifBlank { "Pairing was not approved" })
        }
        val token = approved.optString("token")
        if (token.isBlank()) return PairingResult(false, null, null, "Pairing approved without a scoped token")

        prefs.edit()
            .putString(PREF_HOST_URL, url)
            .putString(PREF_CLIENT_ID, clientId)
            .putString(PREF_HOST_ID, approved.optString("host_id").ifBlank { clientId })
            .putString(PREF_TOKEN, token)
            .apply()
        return PairingResult(true, approved.optString("host_id").ifBlank { clientId }, token, "Pairing approved")
    }

    fun pairedHost(): String? = prefs.getString(PREF_HOST_URL, null)

    fun pairedToken(): String? = prefs.getString(PREF_TOKEN, null)

    fun revokeLocalPairing() {
        prefs.edit().remove(PREF_HOST_URL).remove(PREF_CLIENT_ID).remove(PREF_HOST_ID).remove(PREF_TOKEN).apply()
    }

    private fun postJson(url: String, payload: JSONObject): JSONObject {
        val connection = URL(url).openConnection() as HttpURLConnection
        connection.requestMethod = "POST"
        connection.connectTimeout = 5000
        connection.readTimeout = 5000
        connection.doOutput = true
        connection.setRequestProperty("Content-Type", "application/json")
        connection.outputStream.use { it.write(payload.toString().toByteArray(Charsets.UTF_8)) }
        val body = (if (connection.responseCode in 200..299) connection.inputStream else connection.errorStream)
            ?.bufferedReader()?.use { it.readText() }.orEmpty()
        if (connection.responseCode !in 200..299) throw IllegalStateException(body.ifBlank { "HTTP ${connection.responseCode}" })
        return JSONObject(body)
    }

    private companion object {
        const val PREFS = "mordecai-paired-devices"
        const val PREF_HOST_URL = "host_url"
        const val PREF_CLIENT_ID = "client_id"
        const val PREF_HOST_ID = "host_id"
        const val PREF_TOKEN = "paired_token"
    }
}
