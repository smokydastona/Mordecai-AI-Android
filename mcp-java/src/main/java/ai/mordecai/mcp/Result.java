package ai.mordecai.mcp;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Result envelopes for the Java MCP bridge, matching the Python MCP server
 * contract: every tool returns status in {@code verified / blocked / error}
 * plus machine-readable evidence, never fabricated results.
 */
public final class Result {

    private Result() {
    }

    public static Map<String, Object> verified(String tool, Map<String, Object> data) {
        Map<String, Object> envelope = new LinkedHashMap<>();
        envelope.put("tool", tool);
        envelope.put("status", "verified");
        if (data != null) {
            envelope.putAll(data);
        }
        return envelope;
    }

    public static Map<String, Object> blocked(String tool, String reason, Map<String, Object> data) {
        Map<String, Object> envelope = new LinkedHashMap<>();
        envelope.put("tool", tool);
        envelope.put("status", "blocked");
        envelope.put("reason", reason);
        if (data != null) {
            envelope.putAll(data);
        }
        return envelope;
    }

    public static Map<String, Object> error(String tool, String reason, Map<String, Object> data) {
        Map<String, Object> envelope = new LinkedHashMap<>();
        envelope.put("tool", tool);
        envelope.put("status", "error");
        envelope.put("reason", reason);
        if (data != null) {
            envelope.putAll(data);
        }
        return envelope;
    }

    public static Map<String, Object> data(String key, Object value) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put(key, value);
        return data;
    }
}
