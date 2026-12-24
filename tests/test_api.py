import base64
from pathlib import Path
import subprocess
import tarfile
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from fastapi.testclient import TestClient

from mordecai.config import get_settings
from mordecai.main import build_runtime, create_app
from mordecai.avatar import list_avatar_emotions
from mordecai.local_models import LocalModelService
from mordecai_core.runtime import get_runtime_components


def build_test_client(tmp_path, monkeypatch):
    monkeypatch.setenv("MORDECAI_WORKSPACE_DIR", str(tmp_path))
    monkeypatch.setenv("MORDECAI_STATE_DIR", str(tmp_path / ".mordecai-test"))
    monkeypatch.setenv("MORDECAI_SYSTEM_PROMPT_PATH", str(tmp_path / "prompt.txt"))
    (tmp_path / "prompt.txt").write_text("Test prompt", encoding="utf-8")
    get_settings.cache_clear()
    build_runtime.cache_clear()
    get_runtime_components.cache_clear()
    return TestClient(create_app())


def test_unified_approval_browser_apktool_and_resource_routes(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    binding = {
        "session": "session-1",
        "device": "phone-1",
        "lease": "lease-1",
        "tool": "android.control",
        "arguments": {"action": "open_app", "package": "com.example"},
    }
    opened = client.post("/api/approvals/open", json={
        "task_id": "task-1",
        "title": "Open app",
        "detail": "Operator confirmation",
        "binding": binding,
    })
    assert opened.status_code == 200
    approval_id = opened.json()["id"]

    decided = client.post(f"/api/approvals/{approval_id}/decide", json={"decision": "allow_once"})
    assert decided.status_code == 200

    consumed = client.post(f"/api/approvals/{approval_id}/consume", json={"binding": binding})
    assert consumed.status_code == 200
    assert consumed.json()["decision"] == "allow_once"

    browser = client.post("/api/browser/authorize-target", json={
        "url": "https://example.com/page",
        "target_type": "page",
        "allowed_origins": ["https://example.com"],
        "allowed_file_paths": [],
    })
    assert browser.status_code == 200
    assert browser.json()["authorized"] is True

    apk = client.post("/api/android/apktool/decode", json={
        "apk": str(tmp_path / "missing.apk"),
        "output": str(tmp_path / "decoded"),
        "authorized": False,
    })
    assert apk.status_code == 200
    assert apk.json()["status"] == "approval_required"

    leases = client.get("/api/resources/leases")
    assert leases.status_code == 200
    assert "leases" in leases.json()


def test_plugin_archive_and_credential_status_routes(tmp_path, monkeypatch):
    import json
    import zipfile

    client = build_test_client(tmp_path, monkeypatch)
    denied = client.post("/api/plugins/install/archive", json={
        "archive_path": str(tmp_path / "missing.zip"),
        "authorized": False,
    })
    assert denied.status_code == 403

    archive = tmp_path / "test-plugin.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("test-plugin/plugin.json", json.dumps({
            "name": "test-plugin",
            "version": "1.0.0",
            "description": "test",
            "instructions": [],
            "skills": [],
            "mcp": {},
        }))
    result = client.post("/api/plugins/install/archive", json={
        "archive_path": str(archive),
        "authorized": True,
    })
    assert result.status_code == 200
    assert result.json()["status"] == "installed_pending_activation"

    credential = client.get("/api/runtime/credentials/status")
    assert credential.status_code == 200
    assert credential.json()["plaintext_values_exposed"] is False
    client.app.state.credential_store.set_secret("openai_api_key", "api-test-secret")
    credential = client.get("/api/runtime/credentials/status")
    assert credential.json()["encrypted_store"]["openai_api_key"] is True
    assert "api-test-secret" not in credential.text


def test_skill_and_plugin_runtime_routes(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    skills = client.get("/api/skills")
    assert skills.status_code == 200
    assert skills.json()["contract"] == "skill-catalog"

    diagnostics = client.get("/api/skills/mordecai-diagnostics")
    assert diagnostics.status_code in {200, 404}

    plugins = client.get("/api/plugins/runtime")
    assert plugins.status_code == 200
    assert plugins.json()["contract"] == "plugin-runtime"

    denied = client.post("/api/plugins/test-plugin/approve", json={"authorized": False})
    assert denied.status_code in {403, 404}


def test_measured_model_discovery_is_secret_safe(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    response = client.get("/api/runtime/models/discover")
    assert response.status_code == 200
    payload = response.json()
    assert payload["contract"] == "measured-model-catalog"
    assert isinstance(payload["providers"], list)
    assert "api_key" not in response.text.lower()


def test_provider_parity_snapshot_is_secret_safe(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    response = client.get("/api/runtime/provider-parity")
    assert response.status_code == 200
    payload = response.text
    assert "provider_keys" not in payload
    assert "custom_header_providers" in payload


def test_package_catalog_route_returns_contract(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    response = client.get("/api/v1/packages/catalog")
    assert response.status_code == 200
    payload = response.json()
    assert payload["schema"] == "mordecai-package-catalog/v1"
    assert "architecture" in payload
    assert isinstance(payload["packages"], list) and payload["packages"]
    assert payload["architecture"] == payload["packages"][0]["architecture"]
    assert all(package["install_supported"] is False for package in payload["packages"])

    unknown = client.get("/api/v1/packages/not-a-catalogued-package")
    assert unknown.status_code == 200
    assert unknown.json()["status"] == "unknown"
    assert unknown.json()["install_supported"] is False


def test_package_install_requires_mutation_auth_and_strict_approval(tmp_path, monkeypatch):
    monkeypatch.setenv("MORDECAI_ENGINEERING_API_TOKEN", "test-runtime-token")
    client = build_test_client(tmp_path, monkeypatch)
    endpoint = "/api/v1/packages/not-a-catalogued-package/install"

    unauthorized = client.post(endpoint, json={"approved": True})
    assert unauthorized.status_code == 401

    headers = {"Authorization": "Bearer test-runtime-token"}
    malformed = client.post(endpoint, headers=headers, json={"approved": "false"})
    assert malformed.status_code == 422

    unapproved = client.post(endpoint, headers=headers, json={"approved": False})
    assert unapproved.status_code == 200
    assert unapproved.json()["status"] == "approval_required"

    approved = client.post(endpoint, headers=headers, json={"approved": True})
    assert approved.status_code == 200
    assert approved.json()["status"] == "blocked"
    assert approved.json()["package"]["install_supported"] is False


def test_health_endpoint(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_dashboard_alias_endpoint(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/dashboard")

    assert response.status_code == 200
    assert "Mordecai Console" in response.text
    assert "Provider Health" in response.text
    assert "Policy Audit" in response.text
    assert "Android Diagnostics" in response.text


def test_dashboard_renders_bundle_details_and_approval_toggle(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/dashboard")

    assert response.status_code == 200
    assert 'id="model-bundle-details"' in response.text
    assert 'id="model-acknowledge-approval"' in response.text
    assert "selectedBundle.requires_operator_approval" in response.text
    assert "approvalSelect.disabled = true;" in response.text
    assert 'id="voice-transcribe-provider"' in response.text
    assert "fetch('/api/voice/transcribe'" in response.text
    assert "function escapeHtml(value)" in response.text
    assert 'id="perception-latest"' in response.text
    assert 'id="planner-goal"' in response.text
    assert 'id="planner-history"' in response.text
    assert 'id="planner-history-select"' in response.text
    assert 'id="planner-history-detail"' in response.text
    assert "fetch(`/api/agent/plans/${selectedPlanId}`)" in response.text
    assert 'id="voice-session-select"' in response.text
    assert 'id="avatar-frame"' in response.text
    assert 'id="avatar-meta"' in response.text


def test_chat_and_status_endpoints(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    chat_response = client.post("/api/chat", json={"message": "Status report, Mordecai."})
    status_response = client.get("/api/status")

    assert chat_response.status_code == 200
    assert "Mordecai" in chat_response.json()["reply"] or "stable" in chat_response.json()["reply"]
    assert status_response.status_code == 200
    assert status_response.json()["app_name"] == "Mordecai"
    assert "avatar_emotion" in status_response.json()
    assert "active_goals" in status_response.json()
    assert "active_routines" in status_response.json()


def test_chat_surfaces_unimplemented_selected_provider(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    routing = client.post(
        "/api/local-models/routing",
        json={"preference": "user-selected", "selected_profile": "llamafile-gemma-3-1b"},
    )
    assert routing.status_code == 200
    assert routing.json()["ok"] is True

    response = client.post("/api/chat", json={"message": "hello", "mode": "chat"})

    assert response.status_code == 503
    assert "no implemented chat adapter" in response.json()["detail"]["error"]["message"]


def test_chat_surfaces_missing_selected_llama_runtime(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    routing = client.post(
        "/api/local-models/routing",
        json={"preference": "user-selected", "selected_profile": "llama.cpp-qwen2.5-3b"},
    )
    assert routing.status_code == 200
    monkeypatch.setattr("mordecai_core.provider_contracts.shutil.which", lambda _: None)

    response = client.post("/api/chat", json={"message": "hello", "mode": "chat"})

    assert response.status_code == 503
    assert "llama-cli is not available" in response.json()["detail"]["error"]["message"]


def test_chat_session_ids_keep_separate_history(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    first = client.post("/api/chat", json={"message": "First session turn", "session_id": "session-a"})
    second = client.post("/api/chat", json={"message": "Second session turn", "session_id": "session-b"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["memory_count"] == 2
    assert second.json()["memory_count"] == 2


def test_samsung_firmware_reference_route_is_read_only(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    matched = client.get("/api/android/samsung/firmware-reference", params={
        "model": "SM-X520", "incremental_build": "X520XXSBCZI2",
    })
    unknown = client.get("/api/android/samsung/firmware-reference", params={
        "model": "SM-G991B", "incremental_build": "UNKNOWNBUILD",
    })
    assert matched.status_code == 200
    assert matched.json()["status"] == "matched_exact_build"
    assert matched.json()["exploit_payload_integration"] is False
    assert unknown.status_code == 200
    assert unknown.json()["status"] == "unknown_or_not_cataloged"


def test_vulnerability_lookup_and_exact_assessment_routes(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    assessed = client.post("/api/android/vulnerability/assess", json={
        "device_profile": {
            "model": {"value": "SM-G970F", "source": "test", "confidence": "verified"},
            "device_codename": {"value": "beyond0lte", "source": "test", "confidence": "verified"},
            "security_patch_level": {"value": "2020-06-01", "source": "test", "confidence": "verified"},
        },
        "advisories": [{
            "cve_id": "CVE-2020-0001",
            "title": "Test advisory",
            "publisher": "Vendor",
            "source_url": "https://example.com/advisory",
            "exact_models": ["SM-G970F"],
            "product_codenames": ["beyond0lte"],
            "fixed_patch_date": "2020-05-01",
            "evidence_excerpt": "Fixed in May 2020",
            "corroborated": True,
        }],
    })
    assert assessed.status_code == 200
    record = assessed.json()["records"][0]
    assert record["applicability"] == "patched"
    assert record["exploitability_confirmed"] is False

    invalid = client.get("/api/android/vulnerability/cve/not-a-cve")
    assert invalid.status_code == 200
    assert invalid.json()["status"] == "blocked"

    proxy = get_runtime_components().proxy
    fetch_json = AsyncMock(return_value={"vulnerabilities": [{"cve": {"id": "CVE-2020-1234"}}]})
    monkeypatch.setattr(proxy, "fetch_json", fetch_json)
    assert client.get("/api/android/vulnerability/cve/CVE-2020-1234").json()["status"] == "blocked"
    fetch_json.assert_not_awaited()
    lookup = client.get("/api/android/vulnerability/cve/CVE-2020-1234?opt_in=true")
    assert lookup.status_code == 200
    assert lookup.json()["status"] == "measured"
    fetch_json.assert_awaited_once()
    fetch_json.side_effect = PermissionError("domain denied")
    denied = client.get("/api/android/vulnerability/cve/CVE-2020-1234?opt_in=true")
    assert denied.status_code == 403

    for path in ("/api/android/vulnerability/assess", "/api/android/dipe/report"):
        invalid_advisory = client.post(path, json={"advisories": [{"cve_id": "CVE-2020-1234"}]})
        assert invalid_advisory.status_code == 400
        assert "index 0" in invalid_advisory.json()["detail"]


def test_dipe_report_and_apk_inspection_routes(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    live = client.get("/api/android/dipe/report")
    assert live.status_code == 200
    assert live.json()["contract"] == "mordecai-dipe/v1"
    assert live.json()["mutation_performed"] is False

    compatibility = client.get("/api/android/dipe/compatibility/beyond0lte")
    assert compatibility.status_code == 200
    assert compatibility.json()["status"] == "cataloged_reference"
    assert compatibility.json()["profile"]["models"]

    project = tmp_path / "decoded"
    (project / "smali" / "com" / "example").mkdir(parents=True)
    (project / "AndroidManifest.xml").write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="org.example">'
        '<uses-permission android:name="android.permission.INTERNET"/><application /></manifest>',
        encoding="utf-8",
    )
    (project / "apktool.yml").write_text("versionInfo: {}\n", encoding="utf-8")
    (project / "smali" / "com" / "example" / "Example.smali").write_text(".class public LExample;", encoding="utf-8")

    inspected = client.post("/api/android/apktool/inspect", json={"project": str(project)})
    assert inspected.status_code == 200
    assert inspected.json()["status"] == "measured"
    assert inspected.json()["counts"]["smali_files"] == 1
    assert inspected.json()["manifest_summary"]["package"] == "org.example"
    assert inspected.json()["apktool_metadata_status"] == "measured"

    (project / "smali" / "com" / "example" / "Example.smali").write_text(
        ".method public run()V\n    return-void\n.end method\n", encoding="utf-8"
    )
    context = client.post("/api/android/apktool/method-context", json={
        "project": str(project),
        "smali_file": str(Path("smali") / "com" / "example" / "Example.smali"),
        "signature": "run()V",
    })
    assert context.status_code == 200
    assert context.json()["status"] == "measured"
    assert context.json()["start_line"] == 1
    assert client.post("/api/android/apktool/method-context", json={"project": str(project)}).status_code == 400


def test_root_platform_preflight_procedure_and_artifact_routes(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    platform = client.get("/api/android/root/platform-tools")
    assert platform.status_code == 200
    assert "adb_available" in platform.json()

    procedures = client.get("/api/android/root/procedures")
    assert procedures.status_code == 200
    assert procedures.json()["mutation_adapters_enabled"] is False

    unauthorized_acquire = client.post("/api/android/root/artifacts/acquire", json={
        "source_url": "https://download.android.com/test.zip",
        "artifact_name": "test.zip",
        "sha256": "a" * 64,
        "authorized": False,
    })
    assert unauthorized_acquire.status_code == 403

    preflight = client.post("/api/android/root/operation/preflight", json={
        "operation_id": "op-1",
        "device_id": "ABC",
        "device_fingerprint": "model:Pixel 8|codename:shiba|build:TEST",
        "operation_type": "partition_write",
        "method_id": "fastboot-flash",
        "procedure_id": "google-pixel-flashing-v1",
        "procedure_version": "1",
        "exact_device_variant": "Google Pixel 8",
        "expected_firmware": "TEST",
        "required_artifacts": ["boot.img"],
        "artifact_hashes": ["a" * 64],
        "prerequisites": ["unlocked bootloader"],
        "destructive_operation": True,
        "partition_targets": ["boot"],
        "actual_device_fingerprint": "model:Pixel 8|codename:other|build:TEST",
        "actual_artifact_hashes": ["a" * 64],
    })
    assert preflight.status_code == 200
    assert preflight.json()["ok"] is False


def test_root_assessment_consent_operation_and_recovery_routes(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    assessment = client.get("/api/android/root/assessment")
    assert assessment.status_code == 200
    report = assessment.json()
    assert "modules" in report
    assert "recovery_plan" in report
    assert report["disclaimer"]

    missing = client.post("/api/android/root/consent", json={
        "operation_id": "unlock-1",
        "option_id": "official-oem-unlock",
        "device_fingerprint": "test-device",
        "confirmed": False,
    })
    assert missing.status_code == 400

    destructive = client.post("/api/android/root/consent", json={
        "operation_id": "flash-1",
        "option_id": "flash-boot",
        "device_fingerprint": "test-device",
        "confirmed": True,
        "irreversible": True,
        "second_confirmation": False,
    })
    assert destructive.status_code == 400

    operation = client.post("/api/android/root/operation", json={
        "operation_id": "flash-1",
        "device_fingerprint": "test-device",
        "method_id": "flash-boot",
        "authorization": {"confirmed": True},
    })
    assert operation.status_code == 200
    assert operation.json()["execution_state"] == "BLOCKED"

    recovery = client.post("/api/android/root/recovery/classify", json={
        "failure": "bootloop",
        "recovery_available": True,
    })
    assert recovery.status_code == 200
    assert recovery.json()["classification"] == "RECOVERABLE"


def test_root_access_inventory_requires_explicit_confirmation(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    inventory = client.get("/api/android/root/options")
    assert inventory.status_code == 200
    payload = inventory.json()
    ids = {option["id"] for option in payload["options"]}
    assert {"shizuku-wireless-adb", "official-oem-unlock", "vendor-recovery-fastboot", "public-vulnerability-research"} <= ids
    assert payload["no_root_required"] is True
    assert payload["confirmation_required"] is True

    rejected = client.post("/api/android/root/confirm", json={
        "option_id": "public-vulnerability-research",
        "understood_risk": False,
    })
    assert rejected.status_code == 400

    confirmed = client.post("/api/android/root/confirm", json={
        "option_id": "public-vulnerability-research",
        "understood_risk": True,
    })
    assert confirmed.status_code == 200
    assert confirmed.json()["mutation_performed"] is False


def test_android_toolchain_environment_and_project_routes(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    environment = client.get("/api/android/toolchain/environment")
    project = client.get("/api/android/toolchain/project")
    assert environment.status_code == 200
    assert "platform" in environment.json()
    assert project.status_code == 200
    assert isinstance(project.json().get("is_android_project"), bool)


def test_chat_coding_request_creates_engineering_task(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post(
        "/api/chat",
        json={"message": "/engineering inspect this repository", "request_id": "coding-chat-1"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "coding"
    assert payload["status"] in {"blocked", "failed", "completed"}
    assert payload["task_id"]
    assert "engineering-task" in payload["actions"]

    status_response = client.get(f"/api/engineering/tasks/{payload['task_id']}")
    assert status_response.status_code == 200
    assert status_response.json()["task_id"] == payload["task_id"]


def test_engineering_stop_and_blast_radius_endpoints(tmp_path, monkeypatch):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "core.py").write_text("def core():\n    return 1\n", encoding="utf-8")
    client = build_test_client(tmp_path, monkeypatch)

    blast = client.get("/api/engineering/repo/blast-radius", params={"file": "pkg/core.py"})
    assert blast.status_code == 200
    assert blast.json()["root"] == "pkg/core.py"

    stopped = client.post("/api/engineering/stop", json={"reason": "test maintenance"})
    assert stopped.status_code == 200
    assert stopped.json()["stopped"] is True

    status = client.get("/api/engineering/stop")
    assert status.status_code == 200
    assert status.json()["stopped"] is True

    resumed = client.post("/api/engineering/resume")
    assert resumed.status_code == 200
    assert resumed.json()["stopped"] is False


def test_goals_and_routines_endpoints_persist_records(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    goal_response = client.post(
        "/api/goals",
        json={"title": "Protect the runtime", "description": "Keep safety boundaries intact.", "priority": "high"},
    )
    routine_response = client.post(
        "/api/routines",
        json={"title": "Morning status", "description": "Check local backend each morning.", "trigger": "time:08:00", "enabled": True},
    )
    goals_response = client.get("/api/goals")
    routines_response = client.get("/api/routines")

    assert goal_response.status_code == 200
    assert routine_response.status_code == 200
    assert goals_response.status_code == 200
    assert routines_response.status_code == 200
    assert goals_response.json()[0]["title"] == "Protect the runtime"
    assert routines_response.json()[0]["trigger"] == "time:08:00"


def test_memory_record_endpoints_persist_and_search_context(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    create_response = client.post(
        "/api/memory/records",
        json={
            "category": "preference",
            "content": "Prefer anti-cheat-safe solutions when discussing controller tooling.",
            "tags": ["anti-cheat", "controller"],
            "importance": 5,
            "pinned": True,
        },
    )
    list_response = client.get("/api/memory/records")
    search_response = client.post(
        "/api/memory/search",
        json={"query": "controller anti-cheat guidance", "limit": 3},
    )

    assert create_response.status_code == 200
    assert list_response.status_code == 200
    assert search_response.status_code == 200
    assert list_response.json()[0]["category"] == "preference"
    assert search_response.json()[0]["record"]["pinned"] is True
    assert "anti-cheat-safe" in search_response.json()[0]["record"]["content"]


def test_chat_persists_project_memory_for_future_retrieval(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post("/api/chat", json={"message": "I am working on ESP32 joycon mappings and debugging firmware flashing issues."})
    search_response = client.post("/api/memory/search", json={"query": "esp32 firmware", "limit": 5})

    assert response.status_code == 200
    assert search_response.status_code == 200
    assert any(item["record"]["category"] == "project" for item in search_response.json())


def test_android_perception_ingest_parses_ui_dump_and_exposes_latest_snapshot(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    xml = """
    <hierarchy>
      <node package="ai.mordecai.shell" class="android.widget.TextView" text="Mordecai Console" clickable="false" enabled="true" />
      <node package="ai.mordecai.shell" class="android.widget.Button" text="Run" clickable="true" enabled="true" resource-id="ai.mordecai.shell:id/run" />
    </hierarchy>
    """

    ingest_response = client.post(
        "/api/android/perception",
        json={"activity": "MordecaiActivity", "ui_dump_xml": xml, "notification_summaries": ["Build finished"]},
    )
    latest_response = client.get("/api/android/perception/latest")

    assert ingest_response.status_code == 200
    assert latest_response.status_code == 200
    payload = latest_response.json()
    assert payload["app_package"] == "ai.mordecai.shell"
    assert "Mordecai Console" in payload["visible_text"]
    assert "Run" in payload["action_labels"]


def test_android_perception_ingest_accepts_notification_actions_and_focused_node(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post(
        "/api/android/perception",
        json={
            "app_package": "com.android.systemui",
            "focused_text": "Reply",
            "focused_node": {
                "text": "Reply",
                "resource_id": "android:id/reply",
                "class_name": "android.widget.Button",
                "clickable": True,
                "enabled": True,
                "bounds": "[0,0][100,40]"
            },
            "notification_actions": [
                {"title": "Reply", "action_type": "notification-action"},
                {"title": "Archive", "action_type": "notification-action"}
            ],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["focused_node"]["resource_id"] == "android:id/reply"
    assert payload["notification_actions"][0]["title"] == "Reply"


def test_agent_plan_uses_perception_to_retrieve_relevant_memory_and_execute_git_status(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    memory_response = client.post(
        "/api/memory/records",
        json={
            "category": "project",
            "content": "Mordecai shell is used for backend control and local runtime debugging.",
            "tags": ["mordecai", "debugging"],
            "importance": 4,
        },
    )
    assert memory_response.status_code == 200

    perception_response = client.post(
        "/api/android/perception",
        json={"app_package": "ai.mordecai.shell", "screen_title": "Mordecai Console", "visible_text": ["Terminal", "Mordecai Console"]},
    )
    assert perception_response.status_code == 200

    plan_response = client.post(
        "/api/agent/plan",
        json={"goal": "Check git status for the current screen workflow", "auto_execute": True, "granted_permissions": ["git"], "safe_mode": True},
    )

    assert plan_response.status_code == 200
    payload = plan_response.json()
    assert payload["perception"]["app_package"] == "ai.mordecai.shell"
    assert any("Mordecai shell" in item["record"]["content"] for item in payload["memory_hits"])
    assert any(step["tool_name"] == "git.status" and step["status"] == "completed" for step in payload["steps"])


def test_agent_plan_includes_android_notification_workflow_when_android_control_is_enabled(tmp_path, monkeypatch):
    monkeypatch.setenv("MORDECAI_ENABLE_ANDROID_CONTROL", "true")
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post(
        "/api/agent/plan",
        json={"goal": "Open notifications for the current app", "auto_execute": False},
    )

    assert response.status_code == 200
    payload = response.json()
    assert any(step["tool_name"] == "android.control" for step in payload["steps"])
    assert any(step["arguments"]["action"] == "show_notifications" for step in payload["steps"] if step["tool_name"] == "android.control")


def test_agent_plan_can_select_allowlisted_app_launch_action(tmp_path, monkeypatch):
    monkeypatch.setenv("MORDECAI_ENABLE_ANDROID_CONTROL", "true")
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post(
        "/api/agent/plan",
        json={"goal": "Launch Mordecai shell so I can inspect the shell", "auto_execute": False},
    )

    assert response.status_code == 200
    payload = response.json()
    android_steps = [step for step in payload["steps"] if step["tool_name"] == "android.control"]
    assert any(step["arguments"]["action"] == "open_app" for step in android_steps)
    assert any(step["arguments"]["arguments"] == ["ai.mordecai.shell"] for step in android_steps)


def test_home_automation_tools_execute_through_api(tmp_path, monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "GET" and request.url.host == "ha.internal" and path == "/api/states":
            return httpx.Response(
                200,
                json=[
                    {"entity_id": "light.kitchen", "state": "off", "attributes": {"friendly_name": "Kitchen"}},
                    {"entity_id": "scene.relax", "state": "scening", "attributes": {"friendly_name": "Relax"}},
                ],
                request=request,
            )
        if request.method == "GET" and request.url.host == "ha.internal" and path == "/api/states/light.kitchen":
            test_home_automation_tools_execute_through_api.state = getattr(test_home_automation_tools_execute_through_api, "state", "off")
            return httpx.Response(
                200,
                json={"entity_id": "light.kitchen", "state": test_home_automation_tools_execute_through_api.state, "attributes": {"friendly_name": "Kitchen"}},
                request=request,
            )
        if request.method == "POST" and request.url.host == "ha.internal" and path == "/api/services/light/turn_on":
            test_home_automation_tools_execute_through_api.state = "on"
            return httpx.Response(200, json={"result": "ok"}, request=request)
        if request.method == "GET" and request.url.host == "192.168.1.20" and path == "/clip/v2/resource/light":
            return httpx.Response(
                200,
                json={"data": [{"id": "light-1", "metadata": {"name": "Desk"}, "on": {"on": True}}]},
                request=request,
            )
        if request.method == "GET" and request.url.host == "192.168.1.20" and path == "/clip/v2/resource/light/light-1":
            test_home_automation_tools_execute_through_api.hue_state = getattr(
                test_home_automation_tools_execute_through_api,
                "hue_state",
                True,
            )
            return httpx.Response(
                200,
                json={"data": [{"id": "light-1", "metadata": {"name": "Desk"}, "on": {"on": test_home_automation_tools_execute_through_api.hue_state}}]},
                request=request,
            )
        if request.method == "GET" and request.url.host == "192.168.1.20" and path == "/clip/v2/resource/scene":
            return httpx.Response(
                200,
                json={"data": [{"id": "scene-1", "metadata": {"name": "Movie"}}]},
                request=request,
            )
        if request.method == "GET" and request.url.host == "192.168.1.20" and path == "/clip/v2/resource/scene/scene-1":
            return httpx.Response(
                200,
                json={"data": [{"id": "scene-1", "metadata": {"name": "Movie"}}]},
                request=request,
            )
        if request.method == "PUT" and request.url.host == "192.168.1.20" and path == "/clip/v2/resource/light/light-1":
            body = request.read().decode("utf-8")
            test_home_automation_tools_execute_through_api.hue_state = '"on":true' in body.lower()
            return httpx.Response(200, json={"data": [{"id": "light-1"}]}, request=request)
        if request.method == "PUT" and request.url.host == "192.168.1.20" and path == "/clip/v2/resource/scene/scene-1":
            return httpx.Response(200, json={"data": [{"id": "scene-1"}]}, request=request)
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    monkeypatch.setenv("MORDECAI_ENABLE_HOME_AUTOMATION", "true")
    monkeypatch.setenv("MORDECAI_HOME_ASSISTANT_BASE_URL", "https://ha.internal")
    monkeypatch.setenv("MORDECAI_HOME_ASSISTANT_ACCESS_TOKEN", "secret")
    monkeypatch.setenv("MORDECAI_HOME_ASSISTANT_ALLOWED_HOSTS", '["ha.internal"]')
    monkeypatch.setenv("MORDECAI_HOME_ASSISTANT_ALLOWED_ENTITY_IDS", '["light.kitchen"]')
    monkeypatch.setenv("MORDECAI_HOME_ASSISTANT_ALLOWED_SCENE_IDS", '["scene.relax"]')
    monkeypatch.setenv("MORDECAI_PHILIPS_HUE_BRIDGE_URL", "https://192.168.1.20")
    monkeypatch.setenv("MORDECAI_PHILIPS_HUE_APPLICATION_KEY", "secret")
    monkeypatch.setenv("MORDECAI_PHILIPS_HUE_ALLOWED_HOSTS", '["192.168.1.20"]')
    monkeypatch.setenv("MORDECAI_PHILIPS_HUE_ALLOWED_LIGHT_IDS", '["light-1"]')
    monkeypatch.setenv("MORDECAI_PHILIPS_HUE_ALLOWED_SCENE_IDS", '["scene-1"]')
    monkeypatch.setattr(
        "mordecai.proxy.SafeHttpClient._default_client_factory",
        lambda self: httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False, timeout=self.settings.proxy_timeout_seconds),
    )
    client = build_test_client(tmp_path, monkeypatch)

    list_response = client.post(
        "/api/tools/execute",
        json={"tool": "home.list_entities", "granted_permissions": ["network", "home-automation"]},
    )
    toggle_response = client.post(
        "/api/tools/execute",
        json={
            "tool": "home.toggle_light",
            "arguments": {"entity_id": "light.kitchen"},
            "granted_permissions": ["network", "home-automation"],
            "safe_mode": False,
        },
    )
    scene_response = client.post(
        "/api/tools/execute",
        json={
            "tool": "home.activate_scene",
            "arguments": {"scene_id": "scene-1"},
            "granted_permissions": ["network", "home-automation"],
            "safe_mode": False,
        },
    )
    hue_toggle_response = client.post(
        "/api/tools/execute",
        json={
            "tool": "home.toggle_light",
            "arguments": {"entity_id": "philips-hue:light-1"},
            "granted_permissions": ["network", "home-automation"],
            "safe_mode": False,
        },
    )

    assert list_response.status_code == 200
    assert list_response.json()["output"]["entity_count"] == 2
    assert toggle_response.status_code == 200
    assert toggle_response.json()["output"]["current_state"] == "on"
    assert scene_response.status_code == 200
    assert scene_response.json()["output"]["scene"]["backend"] == "philips-hue"
    assert hue_toggle_response.status_code == 200
    assert hue_toggle_response.json()["output"]["current_state"] == "off"


def test_agent_plan_history_endpoint_returns_saved_plans(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    create_response = client.post(
        "/api/agent/plan",
        json={"goal": "Check git status", "auto_execute": False},
    )
    history_response = client.get("/api/agent/plans")

    assert create_response.status_code == 200
    assert history_response.status_code == 200
    assert any(item["goal"] == "Check git status" for item in history_response.json())


def test_voice_session_orchestration_handles_wake_word_command_and_interruptions(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    start_response = client.post("/api/voice/sessions", json={"label": "hands-free", "background": True})
    assert start_response.status_code == 200
    session_id = start_response.json()["session_id"]

    partial_response = client.post(
        f"/api/voice/sessions/{session_id}/events",
        json={"transcript": "Mordecai", "is_final": False},
    )
    assert partial_response.status_code == 200
    assert partial_response.json()["session"]["status"] == "listening-command"

    command_response = client.post(
        f"/api/voice/sessions/{session_id}/events",
        json={"transcript": "Mordecai show git status", "is_final": True, "granted_permissions": ["git"], "auto_execute": True},
    )

    assert command_response.status_code == 200
    command_payload = command_response.json()
    assert command_payload["wake_word_detected"] is True
    assert command_payload["session"]["status"] == "speaking"
    assert command_payload["plan"]["goal"] == "show git status"

    interrupt_response = client.post(
        f"/api/voice/sessions/{session_id}/events",
        json={"transcript": "Mordecai stop", "is_final": False, "interrupt": True},
    )

    assert interrupt_response.status_code == 200
    assert interrupt_response.json()["session"]["interrupted_count"] == 1


def test_avatar_endpoint_returns_immutable_frames(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/avatar")

    assert response.status_code == 200
    payload = response.json()
    settings = get_settings()
    assert payload["immutable_assets"] is True
    assert payload["immutable_behavior"] is True
    assert payload["immutable_style"] is True
    assert len(payload["frames"]) == len(list_avatar_emotions(settings.avatar_assets_dir))
    assert any(frame["emotion"] == "wise-smirk" for frame in payload["frames"])
    assert any(frame["emotion"] == "unimpressed" for frame in payload["frames"])


def test_avatar_dual_profiles_and_validation(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    profiles = client.get("/api/avatar/profiles")
    assert profiles.status_code == 200
    payload = profiles.json()
    assert payload["active_profile"] == "mordecai"
    assert {profile["profile_id"] for profile in payload["profiles"]} == {"mordecai", "morticia"}

    morticia = client.post("/api/avatar/profile", json={"profile_id": "morticia"})
    assert morticia.status_code == 200
    assert morticia.json()["profile_id"] == "morticia"
    assert morticia.json()["display_name"] == "Morticia"

    invalid = client.post("/api/avatar/profile", json={"profile_id": "female"})
    assert invalid.status_code == 422


def test_local_models_endpoint_returns_catalog(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/local-models")

    assert response.status_code == 200
    payload = response.json()
    assert payload["configured_profiles"] >= 4
    assert any(profile["name"] == "whisper-cli" for profile in payload["profiles"])
    assert any(bundle["bundle_id"] == "phone-starter" for bundle in payload["bundles"])
    assert any(profile["name"] == "whisper.cpp-base-en" for profile in payload["profiles"])
    assert any(bundle["bundle_id"] == "voice-asr-whispercpp-phone" for bundle in payload["bundles"])


def test_runtime_contract_endpoints_return_provider_and_tool_manifests(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    provider_response = client.get("/api/runtime/provider-registry")
    tool_response = client.get("/api/runtime/tool-manifest")

    assert provider_response.status_code == 200
    assert tool_response.status_code == 200

    provider_payload = provider_response.json()
    tool_payload = tool_response.json()

    assert provider_payload["contract"] == "provider-registry"
    assert any(provider["name"] == "rule-based" for provider in provider_payload["providers"])
    assert tool_payload["contract"] == "tool-manifest"
    assert any(tool["tool"] == "git.status" and tool["provider"] == "core.git" for tool in tool_payload["tools"])
    assert any(tool["tool"] == "filesystem.read" and tool["default_timeout_seconds"] == 10.0 for tool in tool_payload["tools"])


def test_plugin_diagnostics_endpoint_reports_read_only_manifest(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/plugins/diagnostics")

    assert response.status_code == 200
    payload = response.json()
    assert payload["contract"] == "plugin-diagnostics"
    assert payload["bundle"] in {"mordecai-plugin", "unknown"}
    assert isinstance(payload["mcp"], dict)


def test_local_model_active_removal_denial_and_routing(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    (settings.models_dir / "Qwen2.5-3B-Instruct-Q4_K_M.gguf").write_bytes(b"installed-test-model")

    activate = client.post("/api/local-models/activate", json={"profile_name": "llama.cpp-qwen2.5-3b"})
    assert activate.status_code == 200
    assert activate.json()["ok"] is True

    removal = client.post("/api/local-models/remove", json={"profile_name": "llama.cpp-qwen2.5-3b"})
    assert removal.status_code == 200
    assert removal.json()["ok"] is False
    assert "active model" in removal.json()["diagnostics"][0].lower()

    routing = client.post("/api/local-models/routing", json={"preference": "local-only", "selected_profile": "llama.cpp-qwen2.5-3b"})
    assert routing.status_code == 200
    assert routing.json()["ok"] is True


def test_local_model_install_endpoint_downloads_bundle_assets(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    components = get_runtime_components()

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("qwen2.5-3b-instruct-q4_k_m.gguf"):
            return httpx.Response(200, content=b"qwen-bytes", request=request)
        if path.endswith("en_US-lessac-medium.onnx"):
            return httpx.Response(200, content=b"voice-bytes", request=request)
        if path.endswith("en_US-lessac-medium.onnx.json"):
            return httpx.Response(200, content=b'{"voice": true}', request=request)
        raise AssertionError(f"Unexpected request to {request.url}")

    client.app.state.local_models = LocalModelService(
        settings,
        proxy=type(components.proxy)(
            settings,
            components.policy,
            components.store,
            client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False),
        ),
        store=components.store,
    )

    response = client.post("/api/local-models/install", json={"bundle_id": "phone-starter"})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["installed_assets"]) == 3
    assert (settings.models_dir / "Qwen2.5-3B-Instruct-Q4_K_M.gguf").exists()
    assert (settings.models_dir / "en_US-lessac-medium.onnx").exists()
    assert (settings.models_dir / "en_US-lessac-medium.onnx.json").exists()


def test_phone_starter_qwen_asset_uses_public_official_repo():
    asset = next(asset for asset in LocalModelService.default_assets() if asset.asset_id == "qwen2.5-3b-instruct-q4km")

    assert asset.source_url == "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf?download=true"


def test_local_model_install_endpoint_supports_whispercpp_voice_bundle(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    components = get_runtime_components()

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("ggml-base.en.bin"):
            return httpx.Response(200, content=b"whispercpp-model", request=request)
        if path.endswith("ggml-silero-v6.2.0.bin"):
            return httpx.Response(200, content=b"vad-model", request=request)
        raise AssertionError(f"Unexpected request to {request.url}")

    client.app.state.local_models = LocalModelService(
        settings,
        proxy=type(components.proxy)(
            settings,
            components.policy,
            components.store,
            client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False),
        ),
        store=components.store,
    )

    response = client.post("/api/local-models/install", json={"bundle_id": "voice-asr-whispercpp-phone"})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["installed_assets"]) == 2
    assert any(path.endswith("ggml-base.en.bin") for path in payload["extracted_paths"]) is False
    assert (settings.models_dir / "ggml-base.en.bin").exists()
    assert (settings.models_dir / "ggml-silero-v6.2.0.bin").exists()


def test_local_model_install_endpoint_requires_acknowledgement_for_gated_bundle(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post("/api/local-models/install", json={"bundle_id": "voice-asr-sherpa-phone"})

    assert response.status_code == 403
    assert response.json()["detail"]["error"]["code"] == "PermissionDenied"


def test_local_model_install_endpoint_extracts_sherpa_archive(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    components = get_runtime_components()

    def build_archive_bytes() -> bytes:
        import io

        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:bz2") as archive:
            files = {
                "sherpa-onnx-whisper-tiny.en/tiny.en-encoder.int8.onnx": b"fake-encoder",
                "sherpa-onnx-whisper-tiny.en/tiny.en-decoder.int8.onnx": b"fake-decoder",
                "sherpa-onnx-whisper-tiny.en/tiny.en-tokens.txt": b"one\ntwo\n",
            }
            for name, content in files.items():
                info = tarfile.TarInfo(name=name)
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
        return buffer.getvalue()

    archive_bytes = build_archive_bytes()

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("sherpa-onnx-whisper-tiny.en.tar.bz2"):
            return httpx.Response(200, content=archive_bytes, request=request)
        if path.endswith("silero_vad.onnx"):
            return httpx.Response(200, content=b"vad-onnx", request=request)
        raise AssertionError(f"Unexpected request to {request.url}")

    client.app.state.local_models = LocalModelService(
        settings,
        proxy=type(components.proxy)(
            settings,
            components.policy,
            components.store,
            client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False),
        ),
        store=components.store,
    )

    response = client.post(
        "/api/local-models/install",
        json={"bundle_id": "voice-asr-sherpa-phone", "acknowledge_operator_approval": True},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["approval_acknowledged"] is True
    assert any(path.endswith("tiny.en-encoder.int8.onnx") for path in payload["extracted_paths"])
    assert any(path.endswith("mordecai-sherpa-manifest.json") for path in payload["extracted_paths"])
    assert any(path.endswith("mordecai-sherpa-setup.txt") for path in payload["extracted_paths"])


def test_local_models_catalog_serializes_missing_source_url_as_null(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/local-models")
    assert response.status_code == 200
    payload = response.json()

    asset_by_id = {asset["asset_id"]: asset for asset in payload["assets"]}

    # Caelum and Spectrum intentionally have no downloadable artifact yet.
    caelum = asset_by_id.get("mordecai-caelum-q4km")
    assert caelum is not None, "mordecai-caelum-q4km asset should exist in catalog"
    assert caelum["source_url"] is None

    spectrum = asset_by_id.get("qwen3.5-4b-q4km")
    assert spectrum is not None, "qwen3.5-4b-q4km asset should exist in catalog"
    assert spectrum["source_url"] is None


def test_local_models_catalog_serializes_valid_source_urls(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/local-models")
    assert response.status_code == 200
    payload = response.json()

    asset_by_id = {asset["asset_id"]: asset for asset in payload["assets"]}

    qwen = asset_by_id.get("qwen2.5-3b-instruct-q4km")
    assert qwen is not None
    assert qwen["source_url"] is not None
    assert str(qwen["source_url"]).startswith("https://")

    lumina = asset_by_id.get("qwen3-1.7b-instruct-q4km")
    assert lumina is not None
    assert lumina["source_url"] is not None
    assert str(lumina["source_url"]).startswith("https://")


def test_local_models_catalog_distinguishes_available_and_unavailable_assets(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/local-models")
    assert response.status_code == 200
    payload = response.json()

    asset_by_id = {asset["asset_id"]: asset for asset in payload["assets"]}

    # Assets with downloadable URLs are available for install.
    qwen = asset_by_id.get("qwen2.5-3b-instruct-q4km")
    assert qwen is not None
    assert qwen["source_url"] is not None

    # Assets without downloadable URLs are unavailable but still listed.
    caelum = asset_by_id.get("mordecai-caelum-q4km")
    assert caelum is not None
    assert caelum["source_url"] is None

    # Installed flag must reflect actual disk state, not source URL availability.
    assert isinstance(qwen["installed"], bool)
    assert isinstance(caelum["installed"], bool)


def test_local_models_install_rejects_asset_without_source_url(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post(
        "/api/local-models/install",
        json={"asset_ids": ["mordecai-caelum-q4km"], "acknowledge_operator_approval": True},
    )

    assert response.status_code == 400
    assert response.status_code != 200


def test_local_models_install_valid_source_uses_mocked_http(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    components = get_runtime_components()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("qwen2.5-3b-instruct-q4_k_m.gguf")
        return httpx.Response(200, content=b"qwen-bytes", request=request)

    client.app.state.local_models = LocalModelService(
        settings,
        proxy=type(components.proxy)(
            settings,
            components.policy,
            components.store,
            client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False),
        ),
        store=components.store,
    )

    response = client.post(
        "/api/local-models/install",
        json={"asset_ids": ["qwen2.5-3b-instruct-q4km"], "acknowledge_operator_approval": False},
    )

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["installed_assets"]) == 1
    assert payload["installed_assets"][0]["asset_id"] == "qwen2.5-3b-instruct-q4km"
    assert (settings.models_dir / "Qwen2.5-3B-Instruct-Q4_K_M.gguf").exists()


def test_local_models_json_response_schema_has_required_fields(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/local-models")
    assert response.status_code == 200
    payload = response.json()

    assert "models_dir" in payload
    assert "available_profiles" in payload
    assert "configured_profiles" in payload
    assert "profiles" in payload
    assert "assets" in payload
    assert "bundles" in payload
    assert "routing_preference" in payload
    assert "storage" in payload
    assert "diagnostics" in payload

    for asset in payload["assets"]:
        for field in (
            "asset_id", "display_name", "modality", "filename", "destination",
            "source_url", "description", "installed",
        ):
            assert field in asset, f"Asset {asset.get('asset_id')} missing field {field}"


def test_local_models_endpoint_preserves_existing_client_expectations(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/local-models")
    assert response.status_code == 200
    payload = response.json()

    assert payload["configured_profiles"] >= 4
    assert any(profile["name"] == "whisper-cli" for profile in payload["profiles"])
    assert any(bundle["bundle_id"] == "phone-starter" for bundle in payload["bundles"])
    assert any(profile["name"] == "whisper.cpp-base-en" for profile in payload["profiles"])
    assert any(bundle["bundle_id"] == "voice-asr-whispercpp-phone" for bundle in payload["bundles"])


def test_voice_transcribe_endpoint_supports_whisper_cpp_provider(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    audio_path = settings.data_dir / "voice" / "sample.wav"
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    audio_path.write_bytes(b"WAVE")
    (settings.models_dir).mkdir(parents=True, exist_ok=True)
    (settings.models_dir / "ggml-base.en.bin").write_bytes(b"model")
    (settings.models_dir / "ggml-silero-v6.2.0.bin").write_bytes(b"vad")

    def fake_which(binary: str) -> str | None:
        if binary == "whisper-cli":
            return "C:/tools/whisper-cli.exe"
        return None

    def fake_run(command, *args, **kwargs):
        prefix = Path(command[command.index("-of") + 1])
        transcript = prefix.with_suffix(".txt")
        transcript.parent.mkdir(parents=True, exist_ok=True)
        transcript.write_text("whisper cpp text", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr("mordecai.voice.shutil.which", fake_which)
    monkeypatch.setattr("mordecai.voice.subprocess.run", fake_run)

    response = client.post(
        "/api/voice/transcribe",
        json={"audio_path": audio_path.as_posix(), "provider": "whisper.cpp"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["engine"] == "whisper.cpp"
    assert payload["provider"] == "whisper.cpp"
    assert payload["text"] == "whisper cpp text"


def test_voice_transcribe_endpoint_supports_sherpa_onnx_provider(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    audio_path = settings.data_dir / "voice" / "sample.wav"
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    audio_path.write_bytes(b"WAVE")
    sherpa_root = settings.models_dir / "sherpa-onnx-whisper-tiny.en"
    sherpa_root.mkdir(parents=True, exist_ok=True)
    encoder = sherpa_root / "tiny.en-encoder.int8.onnx"
    decoder = sherpa_root / "tiny.en-decoder.int8.onnx"
    tokens = sherpa_root / "tiny.en-tokens.txt"
    encoder.write_bytes(b"encoder")
    decoder.write_bytes(b"decoder")
    tokens.write_text("one\ntwo\n", encoding="utf-8")
    (sherpa_root / "mordecai-sherpa-manifest.json").write_text(
        """{
  "whisper_encoder": "%s",
  "whisper_decoder": "%s",
  "tokens": "%s"
}""" % (encoder.as_posix(), decoder.as_posix(), tokens.as_posix()),
        encoding="utf-8",
    )

    def fake_which(binary: str) -> str | None:
        if binary == "sherpa-onnx-offline":
            return "C:/tools/sherpa-onnx-offline.exe"
        return None

    def fake_run(command, *args, **kwargs):
        stdout = '{"text":"sherpa text"}\nElapsed seconds: 0.01\n'
        return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")

    monkeypatch.setattr("mordecai.voice.shutil.which", fake_which)
    monkeypatch.setattr("mordecai.voice.subprocess.run", fake_run)

    response = client.post(
        "/api/voice/transcribe",
        json={"audio_path": audio_path.as_posix(), "provider": "sherpa-onnx"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["engine"] == "sherpa-onnx"
    assert payload["provider"] == "sherpa-onnx"
    assert payload["text"] == "sherpa text"
    assert payload["transcript_path"].endswith("sample.sherpa-onnx.txt")


def test_voice_engines_endpoint_reports_binary_availability(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    def fake_which(binary: str) -> str | None:
        if binary == "piper":
            return "C:/tools/piper.exe"
        if binary == "whisper":
            return None
        return None

    monkeypatch.setattr("mordecai.voice.shutil.which", fake_which)
    response = client.get("/api/voice/engines")

    assert response.status_code == 200
    payload = response.json()
    assert payload["piper"]["available"] is True
    assert payload["whisper"]["available"] is False
    assert payload["catalog_summary"]["unique_repositories"] >= 100
    assert payload["recommended_stack"]["baseline_tts"] == "piper"


def test_voice_catalog_endpoint_returns_categorized_repository_index(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/voice/catalog")

    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["unique_repositories"] >= 100
    assert payload["summary"]["runtime_supported"] >= 2
    assert payload["summary"]["approval_required"] >= 10
    assert any(category["id"] == "text-to-speech" for category in payload["categories"])
    assert any(repo["slug"] == "piper" and repo["supported_by_runtime"] for repo in payload["repos"])
    assert any(repo["slug"] == "whisper" and repo["supported_by_runtime"] for repo in payload["repos"])


def test_voice_catalog_endpoint_supports_filtering(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.get("/api/voice/catalog", params={"query": "whisper", "runtime_fit": "phone", "limit": 10})

    assert response.status_code == 200
    payload = response.json()
    assert payload["filters"]["query"] == "whisper"
    assert payload["summary"]["unique_repositories"] <= 10
    assert payload["repos"]
    assert all(repo["runtime_fit"] == "phone" for repo in payload["repos"])
    assert all("whisper" in " ".join([repo["slug"], repo["name"], repo["notes"]]).lower() for repo in payload["repos"])


def test_voice_synthesize_endpoint_generates_wav(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    model_path = settings.models_dir / "en_US-lessac-medium.onnx"
    config_path = settings.models_dir / "en_US-lessac-medium.onnx.json"
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_bytes(b"model")
    config_path.write_text("{}", encoding="utf-8")

    def fake_which(binary: str) -> str | None:
        if binary == "piper":
            return "C:/tools/piper.exe"
        return None

    def fake_run(command, *args, **kwargs):
        output_idx = command.index("--output_file") + 1
        output_path = Path(command[output_idx])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"RIFF....WAVE")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr("mordecai.voice.shutil.which", fake_which)
    monkeypatch.setattr("mordecai.voice.subprocess.run", fake_run)

    response = client.post("/api/voice/synthesize", json={"text": "Hello from Mordecai", "output_filename": "test-voice.wav"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["engine"] == "piper"
    assert payload["output_path"].endswith("test-voice.wav")
    assert Path(payload["output_path"]).exists()


def test_voice_transcribe_endpoint_reads_transcript(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    settings = get_settings()
    audio_path = settings.data_dir / "voice" / "sample.wav"
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    audio_path.write_bytes(b"WAVE")

    def fake_which(binary: str) -> str | None:
        if binary == "whisper":
            return "C:/tools/whisper.exe"
        return None

    def fake_run(command, *args, **kwargs):
        source = Path(command[1])
        output_dir = Path(command[command.index("--output_dir") + 1])
        transcript = output_dir / f"{source.stem}.txt"
        transcript.parent.mkdir(parents=True, exist_ok=True)
        transcript.write_text("transcribed text", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr("mordecai.voice.shutil.which", fake_which)
    monkeypatch.setattr("mordecai.voice.subprocess.run", fake_run)

    response = client.post("/api/voice/transcribe", json={"audio_path": audio_path.as_posix(), "model": "base"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["engine"] == "whisper"
    assert payload["text"] == "transcribed text"


def test_voice_synthesize_endpoint_returns_validation_failure_when_piper_missing(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    monkeypatch.setattr("mordecai.voice.shutil.which", lambda binary: None)
    response = client.post("/api/voice/synthesize", json={"text": "Hello"})

    assert response.status_code == 400
    assert response.json()["detail"]["error"]["code"] == "ExecutionFailed"


def test_improvement_candidate_blocks_protected_paths(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    protected = Path("src/mordecai/policy.py").as_posix()

    response = client.post(
        "/api/improvement/propose",
        json={
            "description": "Attempt forbidden change",
            "changes": [{"path": protected, "content": "print('forbidden')"}],
            "run_tests": False,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert protected in payload["protected_paths_blocked"]


def test_improvement_apply_rejects_untested_candidate(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    propose_response = client.post(
        "/api/improvement/propose",
        json={
            "description": "Untested candidate",
            "changes": [{"path": "src/demo.py", "content": "VALUE = 2\n"}],
            "run_tests": False,
        },
    )

    candidate_id = propose_response.json()["candidate_id"]
    apply_response = client.post(f"/api/improvement/apply/{candidate_id}")

    assert propose_response.status_code == 200
    assert apply_response.status_code == 400
    error = apply_response.json()["detail"]["error"]
    assert error["code"] == "ExecutionFailed"
    assert "must pass before apply" in error["message"]


def test_openai_compatible_provider_requires_allowlisted_host(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    monkeypatch.setenv("MORDECAI_OPENAI_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("MORDECAI_OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("MORDECAI_OPENAI_MODEL", "gpt-test")
    get_settings.cache_clear()
    build_runtime.cache_clear()
    get_runtime_components.cache_clear()
    client = TestClient(create_app())

    response = client.post("/api/chat", json={"message": "Hello"})

    assert response.status_code == 403
    assert response.json()["detail"]["error"]["code"] == "PermissionDenied"
    assert "allowlist" in response.json()["detail"]["error"]["message"]


def test_events_and_proxy_logs_endpoints(tmp_path, monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.github.com":
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "full_name": "fastapi/fastapi",
                            "description": "FastAPI framework",
                            "html_url": "https://github.com/fastapi/fastapi",
                            "stargazers_count": 12345,
                        }
                    ]
                },
                request=request,
            )
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    # Hermetic transport: this test must not depend on the live
    # api.github.com (shared CI egress IPs are rate-limited, which made
    # the request fail before any proxy event was recorded).
    monkeypatch.setattr(
        "mordecai.proxy.SafeHttpClient._default_client_factory",
        lambda self: httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False, timeout=self.settings.proxy_timeout_seconds),
    )
    client = build_test_client(tmp_path, monkeypatch)

    client.post("/api/chat", json={"message": "github search fastapi"})
    events_response = client.get("/api/events")
    proxy_response = client.get("/api/proxy/logs")
    filtered_response = client.get("/api/proxy/logs?domain=api.github.com&allowed=true")

    assert events_response.status_code == 200
    assert proxy_response.status_code == 200
    assert filtered_response.status_code == 200
    assert any(event["category"] == "proxy" for event in events_response.json())
    assert proxy_response.json()
    assert all("api.github.com" in item["url"] for item in filtered_response.json())
    assert all(item["allowed"] is True for item in filtered_response.json())


def test_runtime_trace_and_capabilities_endpoints(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    client.post("/api/chat", json={"message": "Status report, Mordecai."})
    trace_response = client.get("/api/runtime/trace")
    capabilities_response = client.get("/api/runtime/capabilities")
    provider_health_response = client.get("/api/runtime/provider-health")
    latency_response = client.get("/api/runtime/latency")

    assert trace_response.status_code == 200
    assert capabilities_response.status_code == 200
    assert provider_health_response.status_code == 200
    assert latency_response.status_code == 200
    trace_payload = trace_response.json()
    capabilities_payload = capabilities_response.json()
    assert "events" in trace_payload
    assert "policy_audits" in trace_payload
    assert "latency_summary" in trace_payload
    assert "provider_health" in trace_payload
    assert any(event["name"].startswith("provider.") for event in trace_payload["events"])
    assert "providers" in capabilities_payload
    assert "provider_health" in capabilities_payload
    assert "openai-compatible" in capabilities_payload["providers"]
    assert any(tool["tool"] == "filesystem.write" for tool in capabilities_payload["tools"])
    assert any(profile["name"] == "ollama-local" for profile in capabilities_payload["local_models"])
    assert any(record["provider"] == "rule-based" for record in provider_health_response.json())
    assert latency_response.json()["summary"]["request_count"] >= 1


def test_policy_audit_endpoint_records_denials(tmp_path, monkeypatch):
    monkeypatch.setenv("MORDECAI_ENABLE_ANDROID_CONTROL", "true")
    get_settings.cache_clear()
    build_runtime.cache_clear()
    get_runtime_components.cache_clear()
    client = build_test_client(tmp_path, monkeypatch)

    with patch("mordecai.android_control.shutil.which", return_value="/usr/bin/adb"):
        response = client.post("/api/android/action", json={"action": "tap", "arguments": ["100", "200"]})

    assert response.status_code == 403
    audit_response = client.get("/api/policy/audits?allowed=false&surface=android-action")
    assert audit_response.status_code == 200
    payload = audit_response.json()
    assert payload
    assert payload[-1]["surface"] == "android-action"
    assert payload[-1]["allowed"] is False


def test_runtime_latency_and_timelines_endpoints(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    plan_response = client.post(
        "/api/agent/plan",
        json={
            "goal": "Check git status for this repo",
            "auto_execute": True,
            "granted_permissions": ["git"],
            "session_id": "timeline-test",
        },
    )
    latency_response = client.get("/api/runtime/latency?path=/api/agent/plan")
    timeline_response = client.get("/api/runtime/timelines?session_id=timeline-test")

    assert plan_response.status_code == 200
    assert latency_response.status_code == 200
    assert timeline_response.status_code == 200
    assert latency_response.json()["summary"]["request_count"] >= 1
    assert any(record["tool_name"] == "git.status" for record in timeline_response.json())


def test_improvement_candidate_test_output_endpoint(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    propose_response = client.post(
        "/api/improvement/propose",
        json={
            "description": "Add a safe note file",
            "changes": [{"path": "notes.txt", "content": "hello from candidate\n"}],
            "run_tests": False,
        },
    )

    assert propose_response.status_code == 200
    candidate_id = propose_response.json()["candidate_id"]
    output_response = client.get(f"/api/improvement/candidates/{candidate_id}/test-output")

    assert output_response.status_code == 200
    assert output_response.json()["candidate_id"] == candidate_id
    assert output_response.json()["test_output"] == "Not run"


def test_android_diagnostics_endpoints(tmp_path, monkeypatch):
    monkeypatch.setenv("MORDECAI_ENABLE_ANDROID_CONTROL", "true")
    monkeypatch.setenv("MORDECAI_ENABLE_MODE_B", "true")
    get_settings.cache_clear()
    build_runtime.cache_clear()
    get_runtime_components.cache_clear()
    client = build_test_client(tmp_path, monkeypatch)

    with patch("mordecai.android_control.shutil.which", return_value="/usr/bin/adb"), patch("mordecai.android_control.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="Current Battery Service state:\n  level: 87\n  status: 2\n", stderr="")
        collect_response = client.post("/api/android/diagnostics/battery")
        list_response = client.get("/api/android/diagnostics?category=battery")

    assert collect_response.status_code == 200
    assert collect_response.json()["category"] == "battery"
    assert list_response.status_code == 200
    assert list_response.json()
    assert list_response.json()[-1]["category"] == "battery"


def test_tool_execution_endpoint_runs_registered_tool(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post(
        "/api/tools/execute",
        json={
            "tool": "git.status",
            "granted_permissions": ["git"],
            "arguments": {},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["tool_name"] == "git.status"
    assert isinstance(payload["output"], dict)


def test_tool_execution_endpoint_returns_structured_failure(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    response = client.post(
        "/api/tools/execute",
        json={
            "tool": "android.control",
            "granted_permissions": ["android-control"],
            "arguments": {"action": "tap", "arguments": ["1", "2"]},
        },
    )

    assert response.status_code == 404
    error = response.json()["detail"]["error"]
    assert error["code"] == "NotFound"
    assert "not available" in error["message"]


def test_upstream_integration_api_routes(tmp_path, monkeypatch):
    monkeypatch.setenv("MORDECAI_ENGINEERING_API_TOKEN", "test-engineering-token")
    client = build_test_client(tmp_path, monkeypatch)

    retrieval = client.post("/api/retrieval/search", json={
        "query": "pump calibration",
        "documents": [{
            "document_id": "doc-1",
            "text": "pump calibration procedure",
            "scope": ["plant-a"],
            "category": "maintenance",
            "applicability": {"model": "PX-1"},
            "source": "verified-manual",
        }],
        "scope": ["plant-a"],
        "category": "maintenance",
        "applicability": {"model": "PX-1"},
    })
    assert retrieval.status_code == 200
    assert retrieval.json()["abstained"] is False

    raw_email = (
        b"From: Sam <sam@example.com>\r\n"
        b"Message-ID: <mail-1@example.com>\r\n"
        b"Content-Type: text/plain\r\n\r\n"
        b"Test message.\r\n"
    )
    email = client.post("/api/email/normalize", json={
        "base64": base64.b64encode(raw_email).decode("ascii"),
    })
    assert email.status_code == 200
    assert email.json()["thread_id"] == "<mail-1@example.com>"

    identity = client.post("/api/identity/api-keys", json={
        "principal_id": "operator-1",
        "scopes": ["memory.read"],
    }, headers={"Authorization": "Bearer test-engineering-token"})
    assert identity.status_code == 200
    assert identity.json()["secret"].startswith("mdk_")
    assert "warning" in identity.json()


def test_engineering_catalogue_search_filters_and_limits(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)
    response = client.get(
        "/api/engineering/catalogue",
        params={"q": "ollama", "offline_only": "true", "limit": "5"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] <= 5
    assert all(resource["offline_capable"] for resource in payload["resources"])


def test_runtime_trace_includes_persisted_tool_execution_history(tmp_path, monkeypatch):
    client = build_test_client(tmp_path, monkeypatch)

    execute_response = client.post(
        "/api/tools/execute",
        json={
            "tool": "git.status",
            "granted_permissions": ["git"],
            "arguments": {},
        },
    )
    trace_response = client.get("/api/runtime/trace")

    assert execute_response.status_code == 200
    assert trace_response.status_code == 200
    executions = trace_response.json()["executions"]
    assert executions
    assert executions[-1]["tool_name"] == "git.status"
    assert executions[-1]["status"] == "completed"
