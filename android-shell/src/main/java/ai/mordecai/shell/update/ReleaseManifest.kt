package ai.mordecai.shell.update


/** Strict release document schema for `mordecai-release/v1`. */
data class ReleaseManifest(
    val packageName: String,
    val versionCode: Long,
    val versionName: String,
    val sha256: String,
    val signingCertificateSha256: String,
    val apkAssetName: String,
) {
    fun mismatchFor(
        apkSha256: String,
        actualPackageName: String,
        actualVersionCode: Long,
        actualVersionName: String,
        actualCertificateSha256: String,
    ): String? {
        if (apkSha256 != sha256) return "SHA-256 mismatch"
        if (actualPackageName != packageName) return "package name mismatch"
        if (actualVersionCode != versionCode) return "versionCode mismatch"
        if (actualVersionName != versionName) return "versionName mismatch"
        if (actualCertificateSha256 != signingCertificateSha256) return "signing certificate SHA-256 mismatch"
        return null
    }

    object Parser {
        private const val SCHEMA = "mordecai-release/v1"
        private val REQUIRED_KEYS = setOf(
            "schema", "packageName", "versionCode", "versionName",
            "sha256", "signingCertificateSha256", "apkAssetName",
        )

        fun parse(text: String): ReleaseManifest {
            val root = StrictJsonObject.parse(text)
            if (root.keys != REQUIRED_KEYS) {
                throw ManifestException("manifest keys must be exactly: ${REQUIRED_KEYS.sorted().joinToString()}")
            }
            if (root.string("schema") != SCHEMA) {
                throw ManifestException("unsupported release schema")
            }

            val packageName = root.nonBlankString("packageName")
            val versionName = root.nonBlankString("versionName")
            val sha256 = root.hex("sha256", 64)
            val certificate = root.hex("signingCertificateSha256", 64)
            val assetName = root.nonBlankString("apkAssetName")
            val code = root.positiveLong("versionCode")

            return ReleaseManifest(
                packageName = packageName,
                versionCode = code,
                versionName = versionName,
                sha256 = sha256.lowercase(),
                signingCertificateSha256 = certificate.lowercase(),
                apkAssetName = assetName,
            )
        }

        private class StrictJsonObject private constructor(val values: Map<String, Any?>) {
            val keys: Set<String> = values.keys

            fun string(key: String): String? = values[key] as? String
            fun nonBlankString(key: String): String {
                val value = values[key] as? String
                if (value.isNullOrBlank()) throw ManifestException("$key must be a non-blank string")
                return value
            }
            fun hex(key: String, length: Int): String {
                val value = nonBlankString(key)
                if (value.length != length || value.any { it !in '0'..'9' && it.lowercaseChar() !in 'a'..'f' }) {
                    throw ManifestException("$key must be ${length} hexadecimal characters")
                }
                return value
            }
            fun positiveLong(key: String): Long {
                val value = values[key]
                if (value !is Long || value <= 0) throw ManifestException("$key must be a positive integer")
                return value
            }

            companion object {
                fun parse(text: String): StrictJsonObject {
                    val parser = StrictJsonParser(text)
                    val value = parser.parseValue()
                    parser.skipWhitespace()
                    if (parser.index != text.length) throw ManifestException("manifest has trailing data")
                    if (value !is Map<*, *>) throw ManifestException("manifest must be a JSON object")
                    @Suppress("UNCHECKED_CAST")
                    return StrictJsonObject(value as Map<String, Any?>)
                }
            }
        }

        private class StrictJsonParser(private val text: String) {
            var index = 0

            fun skipWhitespace() {
                while (index < text.length && text[index].isWhitespace()) index++
            }

            fun parseValue(): Any? {
                skipWhitespace()
                if (index >= text.length) throw ManifestException("unexpected end of manifest")
                return when (text[index]) {
                    '{' -> parseObject()
                    '"' -> parseString()
                    '-' ,'0', '1', '2', '3', '4', '5', '6', '7', '8', '9' -> parseNumber()
                    't' -> parseLiteral("true", true)
                    'f' -> parseLiteral("false", false)
                    'n' -> parseLiteral("null", null)
                    '[' -> parseArray()
                    else -> throw ManifestException("invalid JSON value")
                }
            }

            private fun parseObject(): Map<String, Any?> {
                index++
                skipWhitespace()
                val result = linkedMapOf<String, Any?>()
                if (peek('}')) { index++; return result }
                while (true) {
                    skipWhitespace()
                    if (index >= text.length || text[index] != '"') throw ManifestException("manifest object key must be a string")
                    val key = parseString()
                    if (key in result) throw ManifestException("manifest contains duplicate key: $key")
                    skipWhitespace()
                    if (index >= text.length || text[index++] != ':') throw ManifestException("manifest key has no value")
                    result[key] = parseValue()
                    skipWhitespace()
                    if (peek('}')) { index++; return result }
                    if (index >= text.length || text[index++] != ',') throw ManifestException("invalid manifest object")
                }
            }

            private fun parseArray(): List<Any?> {
                index++
                skipWhitespace()
                val result = mutableListOf<Any?>()
                if (peek(']')) { index++; return result }
                while (true) {
                    result += parseValue()
                    skipWhitespace()
                    if (peek(']')) { index++; return result }
                    if (index >= text.length || text[index++] != ',') throw ManifestException("invalid manifest array")
                }
            }

            private fun parseString(): String {
                index++
                val result = StringBuilder()
                while (index < text.length) {
                    val char = text[index++]
                    if (char == '"') return result.toString()
                    if (char == '\\') {
                        if (index >= text.length) throw ManifestException("unterminated string escape")
                        when (val escape = text[index++]) {
                            '"', '\\', '/' -> result.append(escape)
                            'b' -> result.append('\b')
                            'f' -> result.append('\u000c')
                            'n' -> result.append('\n')
                            'r' -> result.append('\r')
                            't' -> result.append('\t')
                            'u' -> {
                                if (index + 4 > text.length) throw ManifestException("invalid unicode escape")
                                val hex = text.substring(index, index + 4)
                                val code = hex.toIntOrNull(16) ?: throw ManifestException("invalid unicode escape")
                                result.append(code.toChar())
                                index += 4
                            }
                            else -> throw ManifestException("invalid string escape")
                        }
                    } else {
                        if (char.code < 0x20) throw ManifestException("invalid control character")
                        result.append(char)
                    }
                }
                throw ManifestException("unterminated manifest string")
            }

            private fun parseNumber(): Long {
                val start = index
                if (text[index] == '-') index++
                val integerStart = index
                while (index < text.length && text[index].isDigit()) index++
                if (integerStart == index) throw ManifestException("invalid JSON number")
                if (index < text.length && (text[index] == '.' || text[index] == 'e' || text[index] == 'E')) {
                    throw ManifestException("versionCode must be an integer")
                }
                val raw = text.substring(start, index)
                return raw.toLongOrNull() ?: throw ManifestException("versionCode must be an integer")
            }

            private fun parseLiteral(literal: String, value: Any?): Any? {
                if (!text.regionMatches(index, literal, 0, literal.length)) {
                    throw ManifestException("invalid JSON literal")
                }
                index += literal.length
                return value
            }

            private fun peek(char: Char): Boolean {
                skipWhitespace()
                return index < text.length && text[index] == char
            }
        }
    }
}

class ManifestException(message: String) : IllegalArgumentException(message)
