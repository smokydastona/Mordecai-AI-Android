package ai.mordecai.shell.runtime

import android.content.Context
import java.io.File
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.PublicKey
import java.security.Signature
import java.security.spec.X509EncodedKeySpec

/**
 * Concrete [RuntimeSignatureVerifier] using Ed25519 signature verification.
 *
 * The trusted public key is embedded in the application at build time and
 * never distributed with release artifacts. Private signing keys never enter
 * the repository.
 *
 * Uses {@link java.security.Signature} with algorithm "Ed25519" (available on
 * Android API 24+ via Conscrypt; minSdk is 26) for real Ed25519 verification.
 * The signature is verified over the SHA-256 digest of the archive
 * (hex-encoded, UTF-8), matching the signing convention used by
 * scripts/release/generate_manifest.py.
 *
 * Fail-closed: any missing key, invalid key, or verification exception
 * returns [RuntimeSignatureVerifier.Result.Unavailable] or
 * [RuntimeSignatureVerifier.Result.InvalidKey], never [Result.Verified].
 */
class Ed25519RuntimeSignatureVerifier(
    private val trustedPublicKeyBase64: String,
) : RuntimeSignatureVerifier {

    override fun verify(archive: File, signature: ByteArray?): RuntimeSignatureVerifier.Result {
        if (signature == null || signature.isEmpty()) {
            return RuntimeSignatureVerifier.Result.Unavailable
        }

        val publicKeyBytes = try {
            android.util.Base64.decode(trustedPublicKeyBase64, android.util.Base64.DEFAULT)
        } catch (_: Exception) {
            return RuntimeSignatureVerifier.Result.InvalidKey
        }

        if (publicKeyBytes.size != 32) {
            return RuntimeSignatureVerifier.Result.InvalidKey
        }

        return try {
            val publicKey = publicKeyFromRawEd25519(publicKeyBytes)
            val archiveDigest = sha256(archive)
            val sig = Signature.getInstance("Ed25519")
            sig.initVerify(publicKey)
            sig.update(archiveDigest.toByteArray(Charsets.UTF_8))
            val isValid = sig.verify(signature)
            if (isValid) RuntimeSignatureVerifier.Result.Verified else RuntimeSignatureVerifier.Result.InvalidSignature
        } catch (_: Exception) {
            RuntimeSignatureVerifier.Result.Unavailable
        }
    }

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        java.io.FileInputStream(file).use { input ->
            val buffer = ByteArray(8192)
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                digest.update(buffer, 0, read)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }

    /**
     * Builds an X.509 SubjectPublicKeyInfo from a raw 32-byte Ed25519 public key.
     *
     * Ed25519 OID: 1.3.101.112
     *
     * SPKI DER layout:
     *   30 <len> 30 05 06 03 2B 65 70 05 00 03 21 00 <32-byte key>
     */
    private fun publicKeyFromRawEd25519(raw: ByteArray): PublicKey {
        // AlgorithmIdentifier: SEQUENCE { OID 1.3.101.112, NULL }
        val algorithmId = byteArrayOf(
            0x30, 0x05, // SEQUENCE, length 5
            0x06, 0x03, 0x2B, 0x65, 0x70, // OID 1.3.101.112
            0x05, 0x00 // NULL
        )
        // SubjectPublicKey: BIT STRING { 0x00 (unused bits), raw key }
        val subjectPublicKey = byteArrayOf(0x03, 0x21, 0x00) + raw // BIT STRING, length 33, unused 0
        // SubjectPublicKeyInfo: SEQUENCE { algorithmId, subjectPublicKey }
        val contentLength = algorithmId.size + subjectPublicKey.size
        val spki = byteArrayOf(0x30, contentLength.toInt().toByte()) + algorithmId + subjectPublicKey
        val spec = X509EncodedKeySpec(spki)
        return KeyFactory.getInstance("Ed25519").generatePublic(spec)
    }

    companion object {
        fun create(context: Context): Ed25519RuntimeSignatureVerifier {
            // The trusted public key is provisioned at build time via a
            // generated resource or BuildConfig field. It must never be
            // hardcoded in source control.
            val key = try {
                context.packageManager
                    .getApplicationInfo(context.packageName, 0)
                    .metaData
                    ?.getString("ai.mordecai.shell.runtime.ED25519_PUBLIC_KEY") ?: ""
            } catch (_: Exception) {
                ""
            }
            return Ed25519RuntimeSignatureVerifier(key)
        }

        fun createFromBase64(publicKeyBase64: String): Ed25519RuntimeSignatureVerifier =
            Ed25519RuntimeSignatureVerifier(publicKeyBase64)
    }
}
