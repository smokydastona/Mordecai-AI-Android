#!/usr/bin/env python3
"""Self-tests for the Mordecai diagnostics MCP server (stdlib only).

Spawns server.py as a subprocess and speaks MCP JSON-RPC over stdio
against (a) a stub Mordecai backend implemented with http.server and
(b) a guaranteed-closed port for the blocked paths.

Run: python3 -m unittest test_server -v   (from this directory)
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

SERVER = Path(__file__).with_name("server.py")


class StubHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence
        pass

    def _json(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        routes = {
            "/health": (200, {"status": "ok", "name": "Mordecai", "environment": "test"}),
            "/api/status": (200, {"app_name": "Mordecai", "mode": "test", "api_key": "SUPERSECRET"}),
            "/api/runtime/capabilities": (200, {"tools": ["a"]}),
            "/api/runtime/provider-health": (200, [{"provider": "rule-based", "status": "healthy"}]),
            "/api/runtime/provider-registry": (200, {"providers": ["rule-based"]}),
            "/api/local-models": (200, {"models": []}),
            "/api/voice/engines": (200, {"engines": {}}),
            "/api/policy/audits": (200, [
                {"allowed": True, "surface": "proxy"},
                {"allowed": False, "surface": "proxy", "reason": "SSRF blocked"},
            ]),
            "/api/events": (200, [{"category": "proxy", "detail": "GET https://api.github.com -> 200"}]),
            "/api/proxy/logs": (200, [{"url": "https://api.github.com", "allowed": True}]),
            "/api/runtime/latency": (200, {"summary": {"count": 1}, "paths": [], "records": []}),
            "/openapi.json": (200, {
                "openapi": "3.1.0", "info": {"title": "Mordecai"},
                "paths": {"/health": {"get": {}}, "/api/fetch": {"post": {}}},
            }),
        }
        code, payload = routes.get(urlparse(self.path).path, (404, {"detail": "not found"}))
        self._json(code, payload)

    def do_POST(self):
        if urlparse(self.path).path == "/api/fetch":
            length = int(self.headers.get("Content-Length") or 0)
            self.rfile.read(length)
            self._json(403, {"detail": {"error": {"code": "PermissionDenied",
                                                   "message": "Loopback destinations are blocked by SSRF policy"}}})
            return
        self._json(404, {"detail": "not found"})


class McpClient:
    def __init__(self, env_extra: dict):
        import os
        env = dict(os.environ)
        env.update(env_extra)
        self.proc = subprocess.Popen(
            [sys.executable, str(SERVER)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env,
        )
        self._id = 0

    def call(self, method, params=None):
        self._id += 1
        msg = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise AssertionError(f"server produced no response for {method}")
        return json.loads(line)

    def tool(self, name, arguments=None):
        resp = self.call("tools/call", {"name": name, "arguments": arguments or {}})
        text = resp["result"]["content"][0]["text"]
        return json.loads(text)

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class DiagnosticsServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
        cls.stub_port = cls.stub.server_address[1]
        cls.thread = threading.Thread(target=cls.stub.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.stub_port}"

    @classmethod
    def tearDownClass(cls):
        cls.stub.shutdown()

    def setUp(self):
        self.client = McpClient({"MORDECAI_BASE_URL": self.base})

    def tearDown(self):
        self.client.close()

    def test_initialize_and_tools_list(self):
        resp = self.client.call("initialize")
        self.assertEqual(resp["result"]["serverInfo"]["name"], "mordecai-diagnostics")
        tools = self.client.call("tools/list")["result"]["tools"]
        names = {t["name"] for t in tools}
        for expected in ["mordecai_health", "mordecai_config", "mordecai_providers",
                         "mordecai_api_surface", "mordecai_policy", "mordecai_logs",
                         "mordecai_repo_tests", "mordecai_device", "mordecai_repair_plan"]:
            self.assertIn(expected, names)

    def test_health_verified_against_stub(self):
        env = self.client.tool("mordecai_health")
        self.assertEqual(env["status"], "verified")
        self.assertEqual(env["evidence"]["payload"]["status"], "ok")

    def test_config_redacts_secrets(self):
        env = self.client.tool("mordecai_config")
        self.assertEqual(env["status"], "verified")
        self.assertNotIn("SUPERSECRET", json.dumps(env))
        self.assertIn("***REDACTED***", json.dumps(env))

    def test_providers_report_stub_verbatim(self):
        env = self.client.tool("mordecai_providers")
        self.assertEqual(env["status"], "verified")
        health = env["evidence"]["endpoints"]["provider_health"]["payload"]
        self.assertEqual(health[0]["provider"], "rule-based")
        self.assertIn("does NOT prove", env["evidence"]["note"])

    def test_api_surface_enumerates_stub_openapi(self):
        env = self.client.tool("mordecai_api_surface")
        self.assertEqual(env["status"], "verified")
        self.assertIn("POST /api/fetch", env["evidence"]["operations"])

    def test_policy_probe_denied_as_expected(self):
        env = self.client.tool("mordecai_policy", {"probe": True})
        self.assertEqual(env["status"], "verified")
        self.assertEqual(env["evidence"]["probe"]["result"], "denied_as_expected")
        self.assertEqual(env["evidence"]["denied_count"], 1)

    def test_logs_return_recent_entries(self):
        env = self.client.tool("mordecai_logs")
        self.assertEqual(env["status"], "verified")
        events = env["evidence"]["endpoints"]["events"]
        self.assertEqual(events["count"], 1)

    def test_repair_plan_against_stub_has_no_backend_unreachable(self):
        env = self.client.tool("mordecai_repair_plan", {"repo_dir": "/nonexistent-mordecai-dir"})
        self.assertEqual(env["status"], "verified")
        findings = " ".join(r["finding"] for r in env["evidence"]["recommendations"])
        self.assertNotIn("Backend unreachable", findings)
        # but repo absence must be declared, not guessed over
        self.assertTrue(any("Repository not located" in s for s in env["evidence"]["insufficient_evidence"]))


class BlockedPathsTest(unittest.TestCase):
    def setUp(self):
        self.closed_base = f"http://127.0.0.1:{free_port()}"
        self.client = McpClient({"MORDECAI_BASE_URL": self.closed_base})

    def tearDown(self):
        self.client.close()

    def test_health_blocked_when_backend_down(self):
        env = self.client.tool("mordecai_health")
        self.assertEqual(env["status"], "blocked")

    def test_providers_blocked_when_backend_down(self):
        env = self.client.tool("mordecai_providers")
        self.assertEqual(env["status"], "blocked")

    def test_policy_probe_blocked_when_backend_down(self):
        env = self.client.tool("mordecai_policy", {"probe": True})
        self.assertEqual(env["status"], "blocked")

    def test_repair_plan_recommends_starting_backend(self):
        env = self.client.tool("mordecai_repair_plan", {"repo_dir": "/nonexistent-mordecai-dir"})
        findings = " ".join(r["finding"] for r in env["evidence"]["recommendations"])
        self.assertIn("Backend unreachable", findings)

    def test_repo_tests_blocked_without_repo(self):
        env = self.client.tool("mordecai_repo_tests", {"repo_dir": "/nonexistent-mordecai-dir"})
        self.assertEqual(env["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
