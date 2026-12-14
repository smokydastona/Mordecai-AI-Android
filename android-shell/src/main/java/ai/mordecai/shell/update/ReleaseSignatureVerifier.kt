package ai.mordecai.shell.update

import java.util.Base64
import java.security.KeyFactory
import java.security.Signature
import java.security.spec.X509EncodedKeySpec

class ReleaseSignatureVerifier(private val publicKeyBase64: String) {
    sealed class Result {
        data object Unavailable : Result()
        data object InvalidKey : Result()
        data object InvalidSignature : Result()
        data object Verified : Result()
    }

    fun verify(message: ByteArray, signature: ByteArray): Result {
        val configured = publicKeyBase64.trim()
        if (configured.isEmpty()) return Result.Unavailable
        if (!configured.matches(Regex("[A-Za-z0-9+/]+={0,2}"))) return Result.InvalidKey
        val rawKey = try {
            Base64.getDecoder().decode(configured)
        } catch (_: IllegalArgumentException) {
            return Result.InvalidKey
        }
        if (rawKey.size != 32) return Result.InvalidKey

        val signatureBytes = parseSignature(signature)
            ?: return Result.InvalidSignature

        return try {
            val derPrefix = byteArrayOf(
                0x30, 0x2a, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65, 0x70, 0x03, 0x21, 0x00,
            )
            val publicKey = KeyFactory.getInstance("Ed25519")
                .generatePublic(X509EncodedKeySpec(derPrefix + rawKey))
            val verifier = Signature.getInstance("Ed25519")
            verifier.initVerify(publicKey)
            verifier.update(message)
            if (verifier.verify(signatureBytes)) Result.Verified else Result.InvalidSignature
        } catch (_: Exception) {
            Result.Unavailable
        }
    }

    private fun parseSignature(signature: ByteArray): ByteArray? {
        val text = signature.toString(Charsets.US_ASCII).trim()
        val bytes = try {
            if (text.length == 128 && text.all { it in '0'..'9' || it.lowercaseChar() in 'a'..'f' }) {
                text.chunked(2).map { it.toIntOrNull(16) ?: return null }.map { it.toByte() }.toByteArray()
            } else if (text.matches(Regex("[A-Za-z0-9+/]+={0,2}"))) {
                Base64.getDecoder().decode(text)
            } else {
                return null
            }
        } catch (_: IllegalArgumentException) {
            return null
        }
        return bytes.takeIf { it.size == 64 }
    }
}
