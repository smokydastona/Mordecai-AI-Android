package ai.mordecai.mcp;

import java.net.URI;
import java.util.regex.Pattern;

/**
 * Enforces loopback-only network access. Only http:// or https:// URLs whose
 * host resolves to the local loopback (127.0.0.1, ::1, localhost) are
 * permitted. All other URLs are blocked.
 */
public final class LoopbackGuard {

    private static final Pattern IPV4_LOOPBACK = Pattern.compile("^127\\.(\\d{1,3}\\.){2}\\d{1,3}$");
    private static final Pattern IPV6_LOOPBACK = Pattern.compile("^(::1|0:0:0:0:0:0:0:1)$", Pattern.CASE_INSENSITIVE);

    private LoopbackGuard() {
    }

    /**
     * Validate and normalize a base URL. Returns the normalized URL string when
     * allowed, or null when it must be blocked.
     */
    public static String validateLoopback(String url) {
        if (url == null || url.isBlank()) {
            return null;
        }
        String trimmed = url.trim();
        URI uri;
        try {
            uri = new URI(trimmed);
        } catch (Exception e) {
            return null;
        }
        String scheme = uri.getScheme();
        if (scheme == null || !scheme.equalsIgnoreCase("http") && !scheme.equalsIgnoreCase("https")) {
            return null;
        }
        String host = uri.getHost();
        if (host == null || host.isBlank()) {
            return null;
        }
        if (uri.getUserInfo() != null) {
            return null;
        }
        String lower = host.toLowerCase(java.util.Locale.ROOT);
        String normalizedHost = lower;
        if (normalizedHost.startsWith("[") && normalizedHost.endsWith("]")) {
            normalizedHost = normalizedHost.substring(1, normalizedHost.length() - 1);
        }
        if (!"localhost".equals(normalizedHost)
                && !IPV4_LOOPBACK.matcher(normalizedHost).matches()
                && !IPV6_LOOPBACK.matcher(normalizedHost).matches()) {
            return null;
        }
        int port = uri.getPort();
        if (port != -1 && (port < 1 || port > 65535)) {
            return null;
        }
        // Normalize to a canonical base URL.
        String path = uri.getPath() == null || uri.getPath().isBlank() ? "" : uri.getPath();
        String query = uri.getQuery() == null ? "" : "?" + uri.getQuery();
        String hostPart = lower.startsWith("[") ? lower : (lower.contains(":") ? "[" + lower + "]" : lower);
        String portPart = (port == -1) ? "" : ":" + port;
        return String.format("%s://%s%s%s%s", scheme.toLowerCase(java.util.Locale.ROOT),
                hostPart, portPart, path, query);
    }
}
