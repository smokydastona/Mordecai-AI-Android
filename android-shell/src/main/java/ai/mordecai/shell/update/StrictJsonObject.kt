package ai.mordecai.shell.update

/**
 * Minimal strict JSON object parser used by the release manifest parser.
 * Provides typed accessors with strict validation for release manifest documents.
 */
class StrictJsonObject private constructor(private val map: Map<String, Any?>) {
    val keys: Set<String> = map.keys

    fun string(key: String): String {
        val value = map[key] ?: throw ManifestException("missing required key: $key")
        return if (value is String) value else throw ManifestException("key $key must be a string")
    }

    fun nonBlankString(key: String): String {
        val value = string(key)
        if (value.isBlank()) throw ManifestException("key $key must not be blank")
        return value
    }

    fun longField(key: String): Long {
        val value = map[key] ?: throw ManifestException("missing required key: $key")
        return when (value) {
            is Int -> value.toLong()
            is Long -> value
            else -> throw ManifestException("key $key must be an integer")
        }
    }

    fun hexString(key: String): String {
        val value = nonBlankString(key)
        if (!value.matches(Regex("^[0-9a-fA-F]{64}$"))) {
            throw ManifestException("key $key must be a 64-character hex string")
        }
        return value.lowercase()
    }

    fun optBoolean(key: String, default: Boolean = false): Boolean {
        val value = map[key] ?: return default
        return if (value is Boolean) value else throw ManifestException("key $key must be a boolean")
    }

    fun optLong(key: String, default: Long): Long {
        val value = map[key] ?: return default
        return when (value) {
            is Int -> value.toLong()
            is Long -> value
            else -> throw ManifestException("key $key must be an integer")
        }
    }

    fun optString(key: String): String? {
        val value = map[key] ?: return null
        return value as String
    }

    fun optObject(key: String): StrictJsonObject? {
        val value = map[key] ?: return null
        return if (value is Map<*, *>) StrictJsonObject(value as Map<String, Any?>) else null
    }

    fun obj(key: String): StrictJsonObject {
        val value = map[key] ?: throw ManifestException("missing required key: $key")
        return if (value is Map<*, *>) StrictJsonObject(value as Map<String, Any?>) else throw ManifestException("key $key must be an object")
    }

    fun array(key: String): org.json.JSONArray? {
        val value = map[key] ?: return null
        return if (value is org.json.JSONArray) value else throw ManifestException("key $key must be an array")
    }

    companion object {
        fun parse(text: String): StrictJsonObject {
            val root = org.json.JSONObject(text)
            return StrictJsonObject(toMap(root))
        }

        private fun toMap(jsonObject: org.json.JSONObject): Map<String, Any?> {
            val map = mutableMapOf<String, Any?>()
            val keys = jsonObject.keys()
            while (keys.hasNext()) {
                val key = keys.next()
                map[key] = toValue(jsonObject.get(key))
            }
            return map
        }

        private fun toValue(value: Any?): Any? = when (value) {
            is org.json.JSONObject -> toMap(value)
            is org.json.JSONArray -> toList(value)
            else -> value
        }

        private fun toList(jsonArray: org.json.JSONArray): List<Any?> {
            return (0 until jsonArray.length()).map { toValue(jsonArray.get(it)) }
        }
    }
}
