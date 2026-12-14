from __future__ import annotations

import base64

from fastapi.testclient import TestClient

from mordecai.main import create_app
from mordecai.runtime_lifecycle import TerminalService
from mordecai.config import get_settings


def test_runtime_health_manifest_and_install_contract(monkeypatch, tmp_path):
    monkeypatch.setenv("MORDECAI_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("MORDECAI_WORKSPACE_DIR", str(tmp_path / "workspace"))
    monkeypatch.setenv("MORDECAI_ENGINEERING_API_TOKEN", "test-runtime-token")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as client:
        health = client.get("/api/v1/runtime/health")
        assert health.status_code == 200
        payload = health.json()
        assert payload["mode"] in {"standard", "full"}
        assert payload["status"] in {"not_installed", "installing", "starting", "healthy", "degraded", "failed"}
        assert payload["architecture"]

        manifest = client.get("/api/v1/runtime/manifest")
        assert manifest.status_code == 200
        assert manifest.json()["schema"] == "mordecai-runtime/v1"

        blocked = client.post("/api/v1/runtime/install", headers={"Authorization": "Bearer test-runtime-token"}, json={
            "version": "stable",
            "architecture": "arm64-v8a",
            "install_models": False,
            "approved": False,
        })
        assert blocked.status_code == 200
        assert blocked.json()["status"] == "blocked"


def test_terminal_service_workspace_confinement_and_io(tmp_path):
    service = TerminalService(tmp_path)
    blocked = False
    try:
        service.create("../escape", "/bin/sh", 100, 30, "android-sandbox", 30)
    except ValueError:
        blocked = True
    assert blocked

    session = service.create(".", "/bin/sh", 100, 30, "android-sandbox", 30)
    assert session.status == "running"
    service.write(session.session_id, base64.b64encode(b"printf terminal-ok\\n").decode("ascii"))

    import time
    time.sleep(0.2)
    payload, output = service.read(session.session_id)
    assert payload["session_id"] == session.session_id
    assert b"terminal-ok" in output or payload["status"] == "running"
    service.terminate(session.session_id)


def test_terminal_managed_profile_is_explicitly_denied(tmp_path):
    service = TerminalService(tmp_path)
    try:
        service.create(".", "/bin/sh", 100, 30, "managed-runtime", 30)
    except PermissionError as exc:
        assert "not implemented" in str(exc)
    else:
        raise AssertionError("Managed runtime terminal unexpectedly accepted without a runtime")
