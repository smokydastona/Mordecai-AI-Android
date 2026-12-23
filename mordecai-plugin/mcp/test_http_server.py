"""End-to-end tests for the Streamable HTTP MCP transport.

All protected requests carry an Authorization header with a valid bearer token.
The server is started with MORDECIA_MCP_TOKENS configured; missing/malformed
configuration must make the transport fail closed.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.request
import urllib.error

# Make the plugin package importable when discovered by unittest from this dir.
_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_ROOT = os.path.dirname(_HERE)
if _PLUGIN_ROOT not in sys.path:
    sys.path.insert(0, _PLUGIN_ROOT)

import uvicorn

from mcp.http_server import app


TOKENS = {
    "read_token": {
        "token": "test-read-token-0123456789abcdef",
        "scopes": ["mcp:read"],
        "user": "alice",
        "expires_at": 9999999999,
    },
    "write_token": {
        "token": "test-write-token-0123456789abcdef",
        "scopes": ["mcp:read", "mcp:write"],
        "user": "bob",
        "expires_at": 9999999999,
    },
    "expired_token": {
        "token": "test-expired-token-0123456789abcdef",
        "scopes": ["mcp:read"],
        "user": "carol",
        "expires_at": 1,
    },
    "revoked_token": {
        "token": "test-revoked-token-0123456789abcdef",
        "scopes": ["mcp:read", "mcp:write"],
        "user": "dave",
        "expires_at": 9999999999,
    },
}

READ_HEADERS = {"Authorization": "Bearer test-read-token-0123456789abcdef"}
WRITE_HEADERS = {"Authorization": "Bearer test-write-token-0123456789abcdef"}
BAD_HEADERS = {"Authorization": "Bearer invalid-token-0000000000000000"}
EXPIRED_HEADERS = {"Authorization": "Bearer test-expired-token-0123456789abcdef"}
REVOKED_HEADERS = {"Authorization": "Bearer test-revoked-token-0123456789abcdef"}


def _free_port() -> int:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _configure_auth(tokens: dict) -> None:
    # Reconfigure the http_server auth_manager singleton for the given tokens.
    import mcp.http_server as http_server_mod

    os.environ["MORDECIA_MCP_TOKENS"] = json.dumps(tokens)
    am = http_server_mod.auth_manager
    am._tokens.clear()
    am._token_hashes.clear()
    am._load_from_env()


class _TestServer:
    def __init__(self) -> None:
        self.port = _free_port()
        self._thread = threading.Thread(
            target=lambda: uvicorn.run(app, host="127.0.0.1", port=self.port, log_level="error"),
            daemon=True,
        )
        self.base = f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        self._thread.start()
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                urllib.request.urlopen(f"{self.base}/health", timeout=1)
                return
            except Exception:
                time.sleep(0.1)
        raise RuntimeError("Test server did not start")

    def post(
        self,
        path: str,
        payload: dict | list,
        headers: dict | None = None,
        timeout: float = 10.0,
    ) -> tuple[int, dict | str]:
        data = json.dumps(payload).encode("utf-8")
        merged = {"Content-Type": "application/json", **(headers or {})}
        req = urllib.request.Request(
            f"{self.base}{path}", data=data, headers=merged, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8") if exc.fp else ""
            try:
                return exc.code, json.loads(body) if body else {}
            except json.JSONDecodeError:
                return exc.code, body

    def get(self, path: str, headers: dict | None = None) -> tuple[int, dict]:
        req = urllib.request.Request(
            f"{self.base}{path}", headers=headers or {}, method="GET"
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8") if exc.fp else ""
            try:
                return exc.code, json.loads(body) if body else {}
            except json.JSONDecodeError:
                return exc.code, body


def _headers_with_session(
    base: dict, session_id: str | None
) -> dict:
    merged = dict(base)
    if session_id:
        merged["Mcp-Session-Id"] = session_id
    return merged


def _initialize(
    server: _TestServer, headers: dict, session_id: str | None = None
) -> tuple[int, dict, str | None]:
    merged = _headers_with_session(headers, session_id)
    code, body = server.post(
        "/mcp",
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0.0"},
            },
        },
        headers=merged,
    )
    sid = None
    if isinstance(body, dict):
        sid = body.get("result", {}).get("sessionId")
    return code, body, sid


# ---------------------------------------------------------------------------
# R001 authentication tests
# ---------------------------------------------------------------------------


def test_missing_auth_rejected() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        # initialize without auth is allowed (lifecycle handshake)
        code, body, session_id = _initialize(server, {})
        assert code == 200, f"Expected 200, got {code}: {body}"

        # tools/list without auth is rejected (protected operation)
        headers = {"Content-Type": "application/json", "Mcp-Session-Id": session_id}
        code, body = server.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            headers=headers,
        )
        assert code == 401, f"Expected 401, got {code}: {body}"
        print("  PASS test_missing_auth_rejected")
    finally:
        pass


def test_tools_list_excludes_unimplemented_registry_entries() -> None:
    _configure_auth(TOKENS)
    import mcp.http_server as http_server_mod

    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, READ_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"
        headers = _headers_with_session(READ_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 20, "method": "tools/list"},
            headers=headers,
        )
        assert code == 200, f"Expected 200, got {code}: {body}"
        names = {tool["name"] for tool in body["result"]["tools"]}
        assert names == set(http_server_mod.HANDLERS) & set(http_server_mod.REGISTRY)
        assert not names.intersection({
            "home.activate_scene", "home.list_entities", "home.list_scenes", "home.toggle_light",
            "mordecai_personality_get", "mordecai_personality_update",
        })
    finally:
        pass


def test_invalid_token_rejected() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, _ = _initialize(server, READ_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"
        session_id = body.get("result", {}).get("sessionId")

        headers = _headers_with_session(BAD_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            headers=headers,
        )
        assert code == 401, f"Expected 401, got {code}: {body}"
        print("  PASS test_invalid_token_rejected")
    finally:
        pass


def test_expired_token_rejected() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, _ = _initialize(server, EXPIRED_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"
        session_id = body.get("result", {}).get("sessionId")

        headers = _headers_with_session(EXPIRED_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 4, "method": "tools/list"},
            headers=headers,
        )
        assert code == 401, f"Expected 401, got {code}: {body}"
        print("  PASS test_expired_token_rejected")
    finally:
        pass


def test_revoked_token_rejected() -> None:
    _configure_auth(TOKENS)
    import mcp.http_server as http_server_mod

    # Revoke on the same AuthManager singleton the HTTP server uses.
    am = http_server_mod.auth_manager
    tok = am.validate("test-revoked-token-0123456789abcdef")
    assert tok is not None, "revoked token should load before revocation"
    am._tokens[tok.token_id].revoked = True
    assert am.validate("test-revoked-token-0123456789abcdef") is None

    server = _TestServer()
    server.start()
    try:
        code, body, _ = _initialize(server, REVOKED_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"
        session_id = body.get("result", {}).get("sessionId")

        headers = _headers_with_session(REVOKED_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 5, "method": "tools/list"},
            headers=headers,
        )
        assert code == 401, f"Expected 401, got {code}: {body}"
        print("  PASS test_revoked_token_rejected")
    finally:
        pass


def test_incorrect_scope_rejected() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, _ = _initialize(server, READ_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"
        session_id = body.get("result", {}).get("sessionId")

        # read-only token cannot call a write-risk tool (git_commit)
        headers = _headers_with_session(READ_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "mordecai_git_commit",
                    "arguments": {"message": "x", "authorized": True},
                },
            },
            headers=headers,
        )
        assert code == 403, f"Expected 403, got {code}: {body}"
        print("  PASS test_incorrect_scope_rejected")
    finally:
        pass


def test_valid_read_only_token() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, READ_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"

        headers = _headers_with_session(READ_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "device_inventory", "arguments": {}},
            },
            headers=headers,
        )
        assert code == 200, f"Expected 200, got {code}: {body}"
        result = body.get("result", {})
        content = result.get("content", [])
        assert len(content) > 0
        envelope = json.loads(content[0]["text"])
        assert envelope["tool"] == "device_inventory"
        assert envelope["status"] in ("verified", "blocked", "error")
        print("  PASS test_valid_read_only_token")
    finally:
        pass


def test_valid_write_token() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, WRITE_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"

        headers = _headers_with_session(WRITE_HEADERS, session_id)
        # git_status is read-only and should work with a write-scoped token too
        code, body = server.post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {"name": "mordecai_git_status", "arguments": {}},
            },
            headers=headers,
        )
        assert code == 200, f"Expected 200, got {code}: {body}"
        print("  PASS test_valid_write_token")
    finally:
        pass


def test_session_reuse_by_different_principal_rejected() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        # Alice authenticates and binds the session
        code, body, session_id = _initialize(server, READ_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"
        assert session_id is not None

        # Same session, now Bob's token -> must be rejected
        headers = _headers_with_session(WRITE_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 9, "method": "tools/list"},
            headers=headers,
        )
        assert code == 403, f"Expected 403, got {code}: {body}"
        print("  PASS test_session_reuse_by_different_principal_rejected")
    finally:
        pass


def test_token_rotation_invalidates_old_token() -> None:
    import mcp.auth as auth_mod

    _configure_auth(TOKENS)
    am = auth_mod.AuthManager()
    old_tok = am.validate("test-read-token-0123456789abcdef")
    assert old_tok is not None

    # Rotate Alice's read token
    am.rotate("read_token", new_token="test-read-token-rotated-new")
    assert am.validate("test-read-token-0123456789abcdef") is None
    assert am.validate("test-read-token-rotated-new") is not None
    print("  PASS test_token_rotation_invalidates_old_token")


# ---------------------------------------------------------------------------
# Original transport tests (updated to carry auth)
# ---------------------------------------------------------------------------


def test_initialize_and_tools_list() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, WRITE_HEADERS)
        assert code == 200, f"Expected 200, got {code}: {body}"
        assert body.get("jsonrpc") == "2.0"
        result = body.get("result", {})
        assert result.get("protocolVersion") == "2024-11-05"
        assert result.get("serverInfo", {}).get("name") == "mordecai-plugin"
        assert session_id is not None, "Session ID should be returned"

        # Now list tools
        headers = _headers_with_session(WRITE_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            headers=headers,
        )
        assert code == 200, f"Expected 200, got {code}: {body}"
        result = body.get("result", {})
        tools = result.get("tools", [])
        assert len(tools) > 50, f"Expected 50+ tools, got {len(tools)}"

        tool_names = {t["name"] for t in tools}
        assert "mordecai_health" in tool_names
        assert "device_inventory" in tool_names

        health_tool = next(t for t in tools if t["name"] == "mordecai_health")
        assert health_tool.get("annotations", {}).get("readOnlyHint") is True

        print("  PASS test_initialize_and_tools_list")
    finally:
        pass


def test_tools_call_read_only() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, READ_HEADERS)
        assert code == 200

        headers = _headers_with_session(READ_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "device_inventory",
                    "arguments": {},
                },
            },
            headers=headers,
        )
        assert code == 200, f"Expected 200, got {code}: {body}"
        result = body.get("result", {})
        content = result.get("content", [])
        assert len(content) > 0
        envelope = json.loads(content[0]["text"])
        assert envelope["tool"] == "device_inventory"
        assert envelope["status"] in ("verified", "blocked", "error")
        print("  PASS test_tools_call_read_only")
    finally:
        pass


def test_tools_call_requires_approval() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, WRITE_HEADERS)
        assert code == 200

        headers = _headers_with_session(WRITE_HEADERS, session_id)
        # Try a tool requiring approval without authorized=true
        code, body = server.post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "mordecai_git_commit",
                    "arguments": {"message": "test commit"},
                },
            },
            headers=headers,
        )
        # Should return 403 (approval required)
        assert code == 403, f"Expected 403, got {code}: {body}"
        print("  PASS test_tools_call_requires_approval")
    finally:
        pass


def test_tools_call_with_approval() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, READ_HEADERS)
        assert code == 200

        headers = _headers_with_session(READ_HEADERS, session_id)
        # git_status is read-only, should work without approval
        code, body = server.post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "mordecai_git_status",
                    "arguments": {},
                },
            },
            headers=headers,
        )
        assert code == 200, f"Expected 200, got {code}: {body}"
        print("  PASS test_tools_call_with_approval")
    finally:
        pass


def test_unknown_method() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, WRITE_HEADERS)
        assert code == 200

        headers = _headers_with_session(WRITE_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/nonexistent",
            },
            headers=headers,
        )
        assert code == 404, f"Expected 404, got {code}: {body}"
        print("  PASS test_unknown_method")
    finally:
        pass


def test_ping() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, WRITE_HEADERS)
        assert code == 200

        headers = _headers_with_session(WRITE_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 7, "method": "ping"},
            headers=headers,
        )
        assert code == 200
        assert body.get("result") == {}
        print("  PASS test_ping")
    finally:
        pass


def test_batch_request() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server, WRITE_HEADERS)
        assert code == 200

        headers = _headers_with_session(WRITE_HEADERS, session_id)
        code, body = server.post(
            "/mcp",
            [
                {"jsonrpc": "2.0", "id": 8, "method": "ping"},
                {"jsonrpc": "2.0", "id": 9, "method": "ping"},
            ],
            headers=headers,
        )
        assert code == 200
        assert isinstance(body, list)
        assert len(body) == 2
        print("  PASS test_batch_request")
    finally:
        pass


def test_health_endpoint() -> None:
    _configure_auth(TOKENS)
    server = _TestServer()
    server.start()
    try:
        code, body = server.get("/health", headers=WRITE_HEADERS)
        assert code == 200
        assert body.get("status") == "ok"
        print("  PASS test_health_endpoint")
    finally:
        pass


if __name__ == "__main__":
    test_missing_auth_rejected()
    test_invalid_token_rejected()
    test_expired_token_rejected()
    test_revoked_token_rejected()
    test_incorrect_scope_rejected()
    test_valid_read_only_token()
    test_valid_write_token()
    test_session_reuse_by_different_principal_rejected()
    test_token_rotation_invalidates_old_token()
    test_initialize_and_tools_list()
    test_tools_call_read_only()
    test_tools_call_requires_approval()
    test_tools_call_with_approval()
    test_unknown_method()
    test_ping()
    test_batch_request()
    test_health_endpoint()
    print("\nAll HTTP MCP tests passed!")
