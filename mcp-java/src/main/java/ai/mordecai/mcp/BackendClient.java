package ai.mordecai.mcp;

import java.io.IOException;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Minimal loopback HTTP client for delegating health checks to the existing
 * Python backend contracts instead of duplicating business logic.
 */
public final class BackendClient {

    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .proxy(ProxySelector.of(null))
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private BackendClient() {
    }

    public static Map<String, Object> getHealth(String baseUrl, String tool) {
        String normalized = LoopbackGuard.validateLoopback(baseUrl);
        if (normalized == null) {
            return Result.blocked(tool, "Only loopback URLs are allowed",
                    Result.data("backend", baseUrl));
        }
        String healthUrl = normalized.endsWith("/") ? normalized + "health" : normalized + "/health";
        try {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(healthUrl))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();
            HttpResponse<String> response = CLIENT.send(request, HttpResponse.BodyHandlers.ofString());
            Map<String, Object> data = new LinkedHashMap<>();
            data.put("backend", normalized);
            if (response.statusCode() == 200) {
                String body = response.body();
                boolean ok = body != null && (body.contains("\"status\":\"ok\"")
                        || body.contains("\"status\": \"ok\"") || body.contains("\"ok\""));
                data.put("reason", ok ? "backend reachable and healthy"
                        : "backend reachable but not healthy");
                if (body != null) {
                    data.put("response", body);
                }
                return ok ? Result.verified(tool, data) : Result.blocked(tool,
                        "backend reachable but not healthy", data);
            }
            data.put("reason", "backend returned HTTP " + response.statusCode());
            return Result.blocked(tool, "backend returned HTTP " + response.statusCode(), data);
        } catch (IOException e) {
            return Result.blocked(tool, "backend unreachable: " + e.getMessage(),
                    Result.data("backend", normalized));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Result.error(tool, "backend check interrupted",
                    Result.data("backend", normalized));
        } catch (Exception e) {
            return Result.error(tool, "unexpected error: " + e.getMessage(),
                    Result.data("backend", normalized));
        }
    }
}
