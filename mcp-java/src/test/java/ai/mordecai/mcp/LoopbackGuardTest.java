package ai.mordecai.mcp;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;

/**
 * Unit tests for loopback URL enforcement. Network is never used.
 */
class LoopbackGuardTest {

    @Test
    void acceptsLocalhost() {
        assertThat(LoopbackGuard.validateLoopback("http://localhost:8000"))
            .isEqualTo("http://localhost:8000");
    }

    @Test
    void accepts127Dot0Dot0Dot1() {
        assertThat(LoopbackGuard.validateLoopback("http://127.0.0.1:8000"))
            .isEqualTo("http://127.0.0.1:8000");
    }

    @Test
    void acceptsIpv6Loopback() {
        assertThat(LoopbackGuard.validateLoopback("http://[::1]:8000/mcp"))
            .isEqualTo("http://[::1]:8000/mcp");
    }

    @Test
    void acceptsHttpsLocalhost() {
        assertThat(LoopbackGuard.validateLoopback("https://localhost/"))
            .isEqualTo("https://localhost/");
    }

    @Test
    void rejectsRemoteHttp() {
        assertThat(LoopbackGuard.validateLoopback("http://example.com:8000")).isNull();
        assertThat(LoopbackGuard.validateLoopback("http://192.168.1.1:8000")).isNull();
        assertThat(LoopbackGuard.validateLoopback("http://10.0.0.5:8080")).isNull();
        assertThat(LoopbackGuard.validateLoopback("http://[fe80::1]:8000")).isNull();
    }

    @Test
    void rejectsNonHttpSchemes() {
        assertThat(LoopbackGuard.validateLoopback("ftp://localhost:21")).isNull();
        assertThat(LoopbackGuard.validateLoopback("file:///etc/passwd")).isNull();
        assertThat(LoopbackGuard.validateLoopback("ws://localhost:8000")).isNull();
    }

    @Test
    void rejectsBlankAndMalformed() {
        assertThat(LoopbackGuard.validateLoopback("")).isNull();
        assertThat(LoopbackGuard.validateLoopback("   ")).isNull();
        assertThat(LoopbackGuard.validateLoopback(null)).isNull();
        assertThat(LoopbackGuard.validateLoopback("not a url")).isNull();
    }
}
