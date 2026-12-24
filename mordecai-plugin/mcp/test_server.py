#!/usr/bin/env python3
"""Self-tests for the Mordecai diagnostics MCP server (stdlib only).

Spawns server.py as a subprocess and speaks MCP JSON-RPC over stdio
against (a) a stub Mordecai backend implemented with http.server and
(b) a guaranteed-closed port for the blocked paths.

Run: python3 -m unittest test_server -v   (from this directory)
"""

from __future__ import annotations

import importlib.util
import json
import os
import socket
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

SERVER = Path(__file__).with_name("server.py")
_SPEC = importlib.util.spec_from_file_location("mordecai_mcp_server", SERVER)
assert _SPEC and _SPEC.loader
SERVER_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(SERVER_MODULE)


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
        if urlparse(self.path).path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/health")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if urlparse(self.path).path == "/oversized":
            body = b"x" * (SERVER_MODULE.MAX_HTTP_RESPONSE_BYTES + 1)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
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
        finally:
            for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                if stream is not None:
                    stream.close()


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
        cls.stub.server_close()

    def setUp(self):
        self.client = McpClient({"MORDECAI_BASE_URL": self.base})

    def tearDown(self):
        self.client.close()

    def test_transport_rejects_external_urls_redirects_and_oversized_responses(self):
        import os
        old_url = os.environ.get("MORDECAI_BASE_URL")
        try:
            os.environ["MORDECAI_BASE_URL"] = "http://example.com:8000"
            with self.assertRaises(ValueError):
                SERVER_MODULE._base_url({})

            os.environ["MORDECAI_BASE_URL"] = self.base
            code, _payload, error, _latency = SERVER_MODULE._http("GET", self.base + "/redirect")
            assert code == 302
            assert error is None

            code, _payload, error, _latency = SERVER_MODULE._http("GET", self.base + "/oversized")
            assert code == 200
            assert "exceeds" in (error or "")
        finally:
            if old_url is None:
                os.environ.pop("MORDECAI_BASE_URL", None)
            else:
                os.environ["MORDECAI_BASE_URL"] = old_url

    def test_initialize_and_tools_list(self):
        resp = self.client.call("initialize")
        self.assertEqual(resp["result"]["serverInfo"]["name"], "mordecai-plugin")
        tools = self.client.call("tools/list")["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertTrue(names <= set(SERVER_MODULE.REGISTRY))
        self.assertNotIn("mordecai_get_file_changes", names)
        for tool in tools:
            assert tool["inputSchema"].get("additionalProperties") is False
        for expected in ["mordecai_health", "mordecai_config", "mordecai_providers",
                         "mordecai_api_surface", "mordecai_policy", "mordecai_logs",
                         "mordecai_repo_tests", "mordecai_device", "mordecai_device_logcat",
                         "device_inventory", "device_inspect", "device_capabilities",
                         "device_bootloader_status", "device_root_status",
                         "device_health_check",
                         "mordecai_repair_plan",
                         "mordecai_engineering_create_task", "mordecai_engineering_run_task",
                         "mordecai_engineering_task_status", "mordecai_repo_summary",
                         "mordecai_repo_search", "mordecai_get_diff",
                         "mordecai_provider_execution_probe", "mordecai_remote_workers",
                         "mordecai_samsung_firmware_reference", "mordecai_android_environment", "mordecai_android_project_detect",
                         "mordecai_android_gradle_build", "mordecai_android_gradle_test",
                         "mordecai_android_apk_inspect", "greenhouse.get_state", "greenhouse.set_mode",
                         "garden.hive_discover", "garden.hive_collect_telemetry",
                         "garden.hive_submit_read_only_task"]:
            self.assertIn(expected, names)

    def test_manifest_audit_reports_real_registry_gaps(self):
        audit = SERVER_MODULE.tool_plugin_manifest_audit({})
        self.assertEqual(audit["status"], "verified")
        self.assertIn("schema_mismatches", audit["evidence"])
        self.assertNotIn("mordecai_get_file_changes", audit["evidence"]["missing_registry"])
        self.assertEqual(audit["evidence"]["schema_mismatches"], [])
        self.assertEqual(audit["evidence"]["missing_handlers"], [])
        self.assertTrue(audit["evidence"]["disabled_tools"])

    def test_mcp_dispatch_rejects_malformed_arguments(self):
        missing_goal = self.client.tool("mordecai_engineering_create_task", {})
        assert missing_goal["status"] == "error"

        unknown = self.client.tool("mordecai_engineering_create_task", {
            "goal": "Fix the parser", "unexpected": True,
        })
        assert unknown["status"] == "error"
        assert "Unknown arguments" in unknown["summary"]

        wrong_type = self.client.tool("mordecai_engineering_task_status", {"task_id": 123})
        assert wrong_type["status"] == "error"

    def test_sensitive_and_remote_tools_fail_closed_until_authorized(self):
        probe = self.client.tool("mordecai_provider_execution_probe", {})
        assert probe["status"] == "approval_required"

        rollback = self.client.tool("mordecai_rollback_file", {"task_id": "task-1", "file": "src/a.py"})
        assert rollback["status"] == "error" or rollback["status"] == "blocked"

        remote = self.client.tool("mordecai_remote_workers", {})
        assert remote["status"] in {"verified", "error"}

        remote_pair = self.client.tool("mordecai_remote_pair", {
            "base_url": "http://127.0.0.1:8765",
            "pairing_secret": "test-secret",
        })
        assert remote_pair["status"] == "approval_required"

        android_build = self.client.tool("mordecai_android_gradle_build", {})
        assert android_build["status"] == "approval_required"

        apk_missing = self.client.tool("mordecai_android_apk_inspect", {})
        assert apk_missing["status"] == "error"

    def test_greenhouse_mutations_and_hive_tasks_fail_closed(self):
        mode = self.client.tool("greenhouse.set_mode", {"mode": "AUTO", "confirm": False})
        assert mode["status"] == "approval_required"
        task = self.client.tool("garden.hive_submit_read_only_task", {"task_type": "reboot"})
        assert task["status"] == "error"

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

    def test_device_logcat_returns_valid_envelope(self):
        env = self.client.tool("mordecai_device_logcat", {"lines": 3})
        self.assertEqual(env["tool"], "mordecai_device_logcat")
        self.assertIn(env["status"], {"verified", "blocked"})
        ev = env["evidence"]
        self.assertEqual(ev.get("cmd"), ["logcat", "-d", "-t", "3"])
        self.assertEqual(ev.get("lines"), 3)
        if env["status"] == "verified":
            self.assertIsInstance(ev.get("logcat"), str)
            self.assertIsInstance(env.get("summary"), str)
        else:
            # Blocked honestly carries a reason, never a fake pass.
            self.assertIn("error", ev)

    def test_default_repo_dir_walk_up_from_subdirectory(self):
        # repo_dir="." from mordecai-plugin/mcp/ must find the checkout root
        # by walking up from cwd (fixes D-2026-003).
        repo_root = Path(__file__).resolve().parents[2]
        mcp_dir = repo_root / "mordecai-plugin" / "mcp"
        old_cwd = Path.cwd()
        try:
            os.chdir(mcp_dir)
            found = SERVER_MODULE._default_repo_dir(None)
            self.assertIsNotNone(found)
            self.assertEqual(found.resolve(), repo_root.resolve())
            self.assertTrue((found / "pyproject.toml").is_file())
            self.assertTrue((found / "src" / "mordecai").is_dir())
        finally:
            os.chdir(old_cwd)

    def test_device_inventory_returns_valid_envelope(self):
        env = self.client.tool("device_inventory")
        self.assertEqual(env["tool"], "device_inventory")
        self.assertIn(env["status"], {"verified", "blocked"})
        ev = env["evidence"]
        self.assertIn("checks", ev)
        self.assertIn("device", ev["checks"])
        device = ev["checks"]["device"]
        self.assertIn("model", device)
        self.assertIn("api_level", device)
        # Every field carries source + confidence.
        for field in device.values():
            self.assertIn("value", field)
            self.assertIn("source", field)
            self.assertIn("confidence", field)

    def test_device_capabilities_returns_valid_envelope(self):
        env = self.client.tool("device_capabilities")
        self.assertEqual(env["tool"], "device_capabilities")
        self.assertIn(env["status"], {"verified", "blocked"})
        ev = env["evidence"]
        self.assertIn("capabilities", ev)
        caps = ev["capabilities"]
        self.assertIn("getprop", caps)
        self.assertIn("available", caps["getprop"])
        self.assertIn("exit_code", caps["getprop"])

    def test_device_bootloader_status_returns_valid_envelope(self):
        env = self.client.tool("device_bootloader_status")
        self.assertEqual(env["tool"], "device_bootloader_status")
        self.assertIn(env["status"], {"verified", "blocked"})
        ev = env["evidence"]
        self.assertIn("checks", ev)
        self.assertIn("bootloader", ev["checks"])
        # Never claims unlockability; just reports observed state.
        self.assertIn("oem_unlock_supported", ev["checks"])
        self.assertIn("ro_secure", ev["checks"])
        self.assertIn("ro_debuggable", ev["checks"])

    def test_device_root_status_returns_valid_envelope(self):
        env = self.client.tool("device_root_status")
        self.assertEqual(env["tool"], "device_root_status")
        self.assertIn(env["status"], {"verified", "blocked"})
        ev = env["evidence"]
        self.assertIn("checks", ev)
        self.assertIn("uid", ev["checks"])
        self.assertIn("su_binary", ev["checks"])
        self.assertIn("magisk", ev["checks"])

    def test_device_health_check_returns_valid_envelope(self):
        env = self.client.tool("device_health_check")
        self.assertEqual(env["tool"], "device_health_check")
        self.assertIn(env["status"], {"verified", "blocked"})
        ev = env["evidence"]
        self.assertIn("checks", ev)
        self.assertIn("getprop_responsive", ev["checks"])
        self.assertIn("pm_responsive", ev["checks"])
        self.assertIn("mordecai_app_installed", ev["checks"])
        self.assertIn("logcat_available", ev["checks"])
        # Honestly reports app absence; never claims installed.
        self.assertIn("installed", ev["checks"]["mordecai_app_installed"])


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
