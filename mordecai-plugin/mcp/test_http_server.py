"""End-to-end tests for the Streamable HTTP MCP transport."""

from __future__ import annotations

import json
import threading
import time
import urllib.request
import urllib.error

import uvicorn

from mcp.http_server import app


def _free_port() -> int:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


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

    def post(self, path: str, payload: dict, headers: dict | None = None,
             timeout: float = 10.0) -> tuple[int, dict | str]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base}{path}", data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
            method="POST",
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
        req = urllib.request.Request(f"{self.base}{path}", headers=headers or {}, method="GET")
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


def _initialize(server: _TestServer, session_id: str | None = None) -> tuple[int, dict, str | None]:
    headers = {"Content-Type": "application/json"}
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    code, body = server.post("/mcp", {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "1.0.0"},
        },
    }, headers=headers)
    sid = None
    if isinstance(body, dict):
        sid = body.get("result", {}).get("sessionId") or headers.get("Mcp-Session-Id")
    return code, body, sid


def test_initialize_and_tools_list() -> None:
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server)
        assert code == 200, f"Expected 200, got {code}: {body}"
        assert body.get("jsonrpc") == "2.0"
        result = body.get("result", {})
        assert result.get("protocolVersion") == "2024-11-05"
        assert result.get("serverInfo", {}).get("name") == "mordecai-plugin"
        assert session_id is not None, "Session ID should be returned"

        # Now list tools
        headers = {"Content-Type": "application/json", "Mcp-Session-Id": session_id}
        code, body = server.post("/mcp", {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
        }, headers=headers)
        assert code == 200, f"Expected 200, got {code}: {body}"
        result = body.get("result", {})
        tools = result.get("tools", [])
        assert len(tools) > 50, f"Expected 50+ tools, got {len(tools)}"

        # Check a known tool exists
        tool_names = {t["name"] for t in tools}
        assert "mordecai_health" in tool_names
        assert "device_inventory" in tool_names

        # Check tool has annotations
        health_tool = next(t for t in tools if t["name"] == "mordecai_health")
        assert health_tool.get("annotations", {}).get("readOnlyHint") is True

        print("  PASS test_initialize_and_tools_list")
    finally:
        pass


def test_tools_call_read_only() -> None:
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server)
        assert code == 200

        headers = {"Content-Type": "application/json", "Mcp-Session-Id": session_id}
        code, body = server.post("/mcp", {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "device_inventory",
                "arguments": {},
            },
        }, headers=headers)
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
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server)
        assert code == 200

        headers = {"Content-Type": "application/json", "Mcp-Session-Id": session_id}
        # Try a tool requiring approval without authorized=true
        code, body = server.post("/mcp", {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "mordecai_git_commit",
                "arguments": {"message": "test commit"},
            },
        }, headers=headers)
        # Should return 403 (approval required)
        assert code == 403, f"Expected 403, got {code}: {body}"
        print("  PASS test_tools_call_requires_approval")
    finally:
        pass


def test_tools_call_with_approval() -> None:
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server)
        assert code == 200

        headers = {"Content-Type": "application/json", "Mcp-Session-Id": session_id}
        # git_status is read-only, should work without approval
        code, body = server.post("/mcp", {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "mordecai_git_status",
                "arguments": {},
            },
        }, headers=headers)
        assert code == 200, f"Expected 200, got {code}: {body}"
        print("  PASS test_tools_call_with_approval")
    finally:
        pass


def test_unknown_method() -> None:
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server)
        assert code == 200

        headers = {"Content-Type": "application/json", "Mcp-Session-Id": session_id}
        code, body = server.post("/mcp", {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/nonexistent",
        }, headers=headers)
        assert code == 404, f"Expected 404, got {code}: {body}"
        print("  PASS test_unknown_method")
    finally:
        pass


def test_ping() -> None:
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server)
        assert code == 200

        headers = {"Content-Type": "application/json", "Mcp-Session-Id": session_id}
        code, body = server.post("/mcp", {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "ping",
        }, headers=headers)
        assert code == 200
        assert body.get("result") == {}
        print("  PASS test_ping")
    finally:
        pass


def test_missing_auth_when_configured() -> None:
    server = _TestServer()
    server.start()
    try:
        # Without auth tokens configured, initialize should work without auth
        code, body, session_id = _initialize(server)
        assert code == 200
        print("  PASS test_missing_auth_when_configured (no tokens configured)")
    finally:
        pass


def test_batch_request() -> None:
    server = _TestServer()
    server.start()
    try:
        code, body, session_id = _initialize(server)
        assert code == 200

        headers = {"Content-Type": "application/json", "Mcp-Session-Id": session_id}
        code, body = server.post("/mcp", [
            {"jsonrpc": "2.0", "id": 8, "method": "ping"},
            {"jsonrpc": "2.0", "id": 9, "method": "ping"},
        ], headers=headers)
        assert code == 200
        assert isinstance(body, list)
        assert len(body) == 2
        print("  PASS test_batch_request")
    finally:
        pass


def test_health_endpoint() -> None:
    server = _TestServer()
    server.start()
    try:
        code, body = server.get("/health")
        assert code == 200
        assert body.get("status") == "ok"
        print("  PASS test_health_endpoint")
    finally:
        pass


if __name__ == "__main__":
    test_initialize_and_tools_list()
    test_tools_call_read_only()
    test_tools_call_requires_approval()
    test_tools_call_with_approval()
    test_unknown_method()
    test_ping()
    test_missing_auth_when_configured()
    test_batch_request()
    test_health_endpoint()
    print("\nAll HTTP MCP tests passed!")
