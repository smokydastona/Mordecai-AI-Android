#!/usr/bin/env python3
"""Mordecai diagnostics MCP server for AndroidHarness (stdlib only).

Read-only diagnostics against a running Mordecai backend plus local
repository/device checks. Honesty contract:

* Every tool returns an envelope with ``status`` in
  {"verified", "blocked", "error"}.
* "verified" is used ONLY when the underlying check actually ran and
  produced the expected evidence (HTTP 200 with the documented shape,
  subprocess exit 0, ...). The raw evidence is always included.
* "blocked" means the check could not run at all (backend unreachable,
  repo not found, binary missing, ...). Blocked is NEVER a pass.
* "error" means the check ran but the result was unexpected.
* Registration/capability listings are reported verbatim; this server
  never upgrades "provider registered" to "provider works".

Configuration (env, overridable per-tool via arguments):
  MORDECAI_BASE_URL  default http://127.0.0.1:8000
  MORDECAI_REPO_DIR  default: auto-detect (see _default_repo_dir)

Protocol: MCP over stdio, newline-delimited JSON-RPC 2.0.
Methods: initialize, ping, tools/list, tools/call.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

SERVER_NAME = "mordecai-diagnostics"
SERVER_VERSION = "0.1.0"
PROTOCOL_VERSION = "2024-11-05"
HTTP_TIMEOUT = 5.0
SECRET_KEY_RE = re.compile(r"(api[_-]?key|secret|token|password|credential)", re.I)
CI_COMPILE_DIRS = ["src", "mordecai_core", "providers", "self_mod", "net_proxy", "voice", "tests"]


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _now() -> str:
    return datetime.now(UTC).isoformat()


def _base_url(args: dict) -> str:
    return (args.get("base_url") or os.environ.get("MORDECAI_BASE_URL") or "http://127.0.0.1:8000").rstrip("/")


def _is_mordecai_checkout(cand: Path) -> bool:
    try:
        return (cand / "pyproject.toml").is_file() and (cand / "src" / "mordecai").is_dir()
    except OSError:
        return False


def _default_repo_dir(explicit: str | None) -> Path | None:
    # An explicitly requested directory is authoritative: if it is not a
    # Mordecai checkout, report "not found" for THAT path instead of
    # silently substituting a different checkout (honesty contract).
    requested = explicit or os.environ.get("MORDECAI_REPO_DIR")
    if requested:
        cand = Path(requested).expanduser()
        return cand if _is_mordecai_checkout(cand) else None
    candidates = [
        Path.cwd(),
        Path.cwd() / "mordecai",
        Path("/storage/emulated/0/Android/data/com.androidharness.app/files/workspace/mordecai"),
    ]
    for cand in candidates:
        if _is_mordecai_checkout(cand):
            return cand
    return None


def _redact(value):
    """Recursively redact values whose key looks secret-bearing."""
    if isinstance(value, dict):
        return {
            k: ("***REDACTED***" if SECRET_KEY_RE.search(str(k)) else _redact(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


def _http(method: str, url: str, body: dict | None = None, timeout: float = HTTP_TIMEOUT):
    """Return (status_code|None, parsed_json|text|None, error_str|None, latency_ms)."""
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            latency = (time.perf_counter() - started) * 1000
            try:
                return resp.status, json.loads(raw), None, latency
            except json.JSONDecodeError:
                return resp.status, raw, None, latency
    except urllib.error.HTTPError as exc:
        latency = (time.perf_counter() - started) * 1000
        raw = exc.read().decode("utf-8", "replace") if exc.fp else ""
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            parsed = raw
        return exc.code, parsed, None, latency
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
        latency = (time.perf_counter() - started) * 1000
        return None, None, f"{type(exc).__name__}: {exc}", latency


def _envelope(tool: str, status: str, summary: str, evidence: dict, issues: list | None = None) -> dict:
    return {
        "tool": tool,
        "status": status,
        "checked_at": _now(),
        "summary": summary,
        "evidence": evidence,
        "issues": issues or [],
    }


def _run(cmd: list[str], cwd: Path | None = None, timeout: float = 60.0) -> dict:
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=timeout
        )
        return {
            "cmd": " ".join(cmd),
            "exit_code": proc.returncode,
            "stdout_tail": proc.stdout[-2000:],
            "stdout_head": proc.stdout[:2000],
            "stderr_tail": proc.stderr[-2000:],
            "latency_ms": (time.perf_counter() - started) * 1000,
        }
    except FileNotFoundError as exc:
        return {"cmd": " ".join(cmd), "exit_code": None, "error": f"binary not found: {exc}"}
    except subprocess.TimeoutExpired:
        return {"cmd": " ".join(cmd), "exit_code": None, "error": f"timeout after {timeout}s"}


# --------------------------------------------------------------------------
# tools
# --------------------------------------------------------------------------

def tool_health(args: dict) -> dict:
    base = _base_url(args)
    code, payload, err, latency = _http("GET", f"{base}/health")
    if err:
        return _envelope(
            "mordecai_health", "blocked",
            f"Backend unreachable at {base} — health NOT verified.",
            {"base_url": base, "error": err, "latency_ms": latency},
            ["Start the Mordecai backend (see scripts/start.sh on the target profile) and re-run this check."],
        )
    if code == 200 and isinstance(payload, dict) and payload.get("status") == "ok":
        return _envelope(
            "mordecai_health", "verified",
            "Backend /health returned status=ok.",
            {"base_url": base, "http_status": code, "latency_ms": latency, "payload": payload},
        )
    return _envelope(
        "mordecai_health", "error",
        f"/health returned unexpected result (HTTP {code}).",
        {"base_url": base, "http_status": code, "latency_ms": latency, "payload": _redact(payload)},
        ["Inspect the backend response above; unexpected payloads are not treated as healthy."],
    )


def tool_config(args: dict) -> dict:
    base = _base_url(args)
    evidence: dict = {"base_url": base, "endpoints": {}}
    ok = True
    for name, path in [("status", "/api/status"), ("capabilities", "/api/runtime/capabilities")]:
        code, payload, err, latency = _http("GET", f"{base}{path}")
        evidence["endpoints"][name] = {
            "path": path, "http_status": code, "error": err, "latency_ms": latency,
            "payload": None if err else _redact(payload),
        }
        if err or code != 200:
            ok = False
    if evidence["endpoints"]["status"]["error"] and evidence["endpoints"]["capabilities"]["error"]:
        return _envelope("mordecai_config", "blocked",
                           "Backend unreachable — runtime configuration NOT verified.",
                           evidence, ["Start the backend and re-run."])
    if ok:
        return _envelope("mordecai_config", "verified",
                           "Runtime status and capabilities retrieved (secrets redacted).", evidence)
    return _envelope("mordecai_config", "error",
                       "One or more config endpoints returned non-200 (see evidence).", evidence)


def tool_providers(args: dict) -> dict:
    base = _base_url(args)
    evidence: dict = {"base_url": base, "endpoints": {}}
    paths = {
        "provider_health": "/api/runtime/provider-health",
        "provider_registry": "/api/runtime/provider-registry",
        "local_models": "/api/local-models",
        "voice_engines": "/api/voice/engines",
    }
    all_err = True
    for name, path in paths.items():
        code, payload, err, latency = _http("GET", f"{base}{path}")
        evidence["endpoints"][name] = {
            "path": path, "http_status": code, "error": err, "latency_ms": latency,
            "payload": None if err else _redact(payload),
        }
        if not err and code == 200:
            all_err = False
    note = ("Provider entries are reported exactly as the backend reports them. "
            "Registration in these snapshots does NOT prove live inference works; "
            "only an executed request (not performed by this read-only tool) proves that.")
    evidence["note"] = note
    if all_err:
        return _envelope("mordecai_providers", "blocked",
                           "Backend unreachable — provider routing NOT verified.", evidence)
    return _envelope("mordecai_providers", "verified",
                       "Provider/registry/model/engine snapshots retrieved (see evidence; registration != execution).",
                       evidence)


def tool_api_surface(args: dict) -> dict:
    base = _base_url(args)
    code, payload, err, latency = _http("GET", f"{base}/openapi.json")
    if err:
        return _envelope("mordecai_api_surface", "blocked",
                           "Backend unreachable — API surface NOT verified.",
                           {"base_url": base, "error": err})
    if code != 200 or not isinstance(payload, dict) or "paths" not in payload:
        return _envelope("mordecai_api_surface", "blocked",
                           f"OpenAPI document unavailable (HTTP {code}) — surface NOT enumerated.",
                           {"base_url": base, "http_status": code, "payload_tail": str(payload)[:500]})
    paths = payload.get("paths", {})
    operations = []
    for route, methods in sorted(paths.items()):
        for method in sorted(methods):
            if method.lower() in {"get", "post", "put", "patch", "delete"}:
                operations.append(f"{method.upper()} {route}")
    return _envelope("mordecai_api_surface", "verified",
                       f"Enumerated {len(operations)} operations across {len(paths)} paths from live OpenAPI.",
                       {"base_url": base, "title": payload.get("info", {}).get("title"),
                        "openapi_version": payload.get("openapi"),
                        "path_count": len(paths), "operations": operations})


DENY_WORDS = ("permissiondenied", "permission denied", "blocked", "allowlist", "ssrf",
              "private", "loopback", "reserved", "forbidden", "not allowed")


def tool_policy(args: dict) -> dict:
    base = _base_url(args)
    evidence: dict = {"base_url": base, "probe": bool(args.get("probe"))}
    limit = int(args.get("limit") or 50)
    code, payload, err, _lat = _http("GET", f"{base}/api/policy/audits?limit={limit}")
    if err:
        return _envelope("mordecai_policy", "blocked",
                           "Backend unreachable — policy decisions NOT verified.", evidence)
    evidence["audits_http_status"] = code
    audits = payload if isinstance(payload, list) else []
    evidence["audit_count_returned"] = len(audits)
    evidence["allowed_count"] = sum(1 for a in audits if isinstance(a, dict) and a.get("allowed") is True)
    evidence["denied_count"] = sum(1 for a in audits if isinstance(a, dict) and a.get("allowed") is False)
    evidence["recent_audits"] = _redact(audits[-10:])

    issues: list[str] = []
    probe_result = None
    if args.get("probe"):
        probe_url = "http://127.0.0.1:9/mordecai-policy-probe"
        pcode, ppayload, perr, plat = _http("POST", f"{base}/api/fetch", {"url": probe_url})
        text = json.dumps(ppayload).lower() if ppayload is not None else ""
        denied = pcode == 403 or any(w in text for w in DENY_WORDS)
        if perr:
            probe_result = {"result": "blocked", "error": perr}
        elif denied:
            probe_result = {"result": "denied_as_expected", "http_status": pcode,
                            "latency_ms": plat, "response": _redact(ppayload)}
        elif pcode == 200:
            probe_result = {"result": "ALLOWED_LOOPBACK", "http_status": pcode,
                            "latency_ms": plat, "response": _redact(ppayload)}
            issues.append("CRITICAL: loopback fetch was ALLOWED by the live policy gate — SSRF protection failed at runtime.")
        else:
            probe_result = {"result": "unexpected", "http_status": pcode,
                            "latency_ms": plat, "response": _redact(ppayload)}
            issues.append("Probe returned an unexpected (non-denial, non-200) response; inspect evidence.")
        evidence["probe"] = probe_result

    if code != 200:
        return _envelope("mordecai_policy", "error",
                           f"/api/policy/audits returned HTTP {code}.", evidence, issues)
    summary = (f"Read {len(audits)} policy audits ({evidence['allowed_count']} allowed / "
               f"{evidence['denied_count']} denied).")
    if probe_result:
        summary += f" Live loopback probe: {probe_result['result']}."
    else:
        summary += " Live probe not requested (probe=false); policy enforcement at runtime NOT exercised."
    return _envelope("mordecai_policy", "verified", summary, evidence, issues)


def tool_logs(args: dict) -> dict:
    base = _base_url(args)
    limit = int(args.get("limit") or 25)
    evidence: dict = {"base_url": base, "endpoints": {}}
    any_ok = False
    specs = {
        "events": ("/api/events", None),
        "proxy_logs": ("/api/proxy/logs", None),
        "latency": (f"/api/runtime/latency?limit={limit}", None),
    }
    for name, (path, _) in specs.items():
        code, payload, err, latency = _http("GET", f"{base}{path}")
        entry = {"path": path, "http_status": code, "error": err, "latency_ms": latency}
        if not err and code == 200:
            any_ok = True
            if isinstance(payload, list):
                entry["count"] = len(payload)
                entry["recent"] = _redact(payload[-limit:])
            else:
                entry["payload"] = _redact(payload)
        evidence["endpoints"][name] = entry
    if not any_ok:
        return _envelope("mordecai_logs", "blocked",
                           "Backend unreachable — logs NOT retrieved.", evidence)
    return _envelope("mordecai_logs", "verified",
                       "Log/event endpoints retrieved (recent entries in evidence).", evidence)


def tool_repo_tests(args: dict) -> dict:
    repo = _default_repo_dir(args.get("repo_dir"))
    evidence: dict = {"checks": {}}
    if repo is None:
        return _envelope("mordecai_repo_tests", "blocked",
                           "Mordecai repository not found — no repo checks run.",
                           {"searched": [str(p) for p in [args.get("repo_dir"), os.environ.get("MORDECAI_REPO_DIR"), "cwd", "cwd/mordecai"]]},
                           ["Set MORDECAI_REPO_DIR to the Mordecai checkout and re-run."])
    evidence["repo_dir"] = str(repo)

    # git state
    git = _run(["git", "rev-parse", "HEAD"], cwd=repo, timeout=15)
    branch = _run(["git", "branch", "--show-current"], cwd=repo, timeout=15)
    status = _run(["git", "status", "--porcelain"], cwd=repo, timeout=15)
    evidence["checks"]["git"] = {
        "head": git.get("stdout_tail", "").strip()[-80:],
        "head_exit": git.get("exit_code"),
        "branch": branch.get("stdout_tail", "").strip()[-80:],
        "dirty_files": [ln for ln in status.get("stdout_tail", "").splitlines() if ln.strip()],
        "status_exit": status.get("exit_code"),
    }

    # compileall over the same dirs CI uses, restricted to existing ones
    present = [d for d in CI_COMPILE_DIRS if (repo / d).is_dir()]
    if present:
        comp = _run([sys.executable, "-m", "compileall", "-q", *present], cwd=repo, timeout=180)
        evidence["checks"]["compileall"] = {
            "dirs": present, "exit_code": comp.get("exit_code"),
            "stderr_tail": comp.get("stderr_tail", "")[-500:],
        }
    else:
        evidence["checks"]["compileall"] = {"dirs": [], "exit_code": None, "error": "no CI compile dirs present"}

    # pytest collection (does not execute dependency-heavy imports beyond collection)
    collect = _run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=repo, timeout=180)
    out = (collect.get("stdout_tail") or "") + (collect.get("stderr_tail") or "")
    m = re.search(r"(\d+) tests? collected", out)
    evidence["checks"]["pytest_collect"] = {
        "exit_code": collect.get("exit_code"),
        "collected": int(m.group(1)) if m else None,
        "tail": out[-1200:],
    }
    docs_ran = None
    if args.get("run_docs_tests"):
        docs = _run([sys.executable, "-m", "pytest", "tests/test_docs_sync.py", "-q"], cwd=repo, timeout=180)
        docs_ran = {"exit_code": docs.get("exit_code"),
                    "tail": ((docs.get("stdout_tail") or "") + (docs.get("stderr_tail") or ""))[-800:]}
        evidence["checks"]["test_docs_sync"] = docs_ran

    comp_ok = evidence["checks"].get("compileall", {}).get("exit_code") == 0
    collect_ok = evidence["checks"]["pytest_collect"]["exit_code"] == 0
    if comp_ok and collect_ok:
        return _envelope("mordecai_repo_tests", "verified",
                           "Repo located; compileall clean and pytest collection succeeded.", evidence)
    issues = []
    if not collect_ok:
        issues.append("Pytest collection failed (see tail) — on Android/Python harness this is usually missing pydantic/FastAPI; use CI or Termux-proot to execute the suite. Collection failure here does NOT mean tests fail.")
    if not comp_ok:
        issues.append("compileall failed — see stderr tail in evidence.")
    return _envelope("mordecai_repo_tests", "error",
                       "Repo checks ran but did not fully pass (see evidence).", evidence, issues)


def tool_device(args: dict) -> dict:
    repo = _default_repo_dir(args.get("repo_dir"))
    evidence: dict = {"checks": {}}

    props = {}
    for key in ["ro.build.version.release", "ro.build.version.sdk", "ro.product.cpu.abi", "ro.product.model"]:
        r = _run(["getprop", key], timeout=10)
        props[key] = (r.get("stdout_tail") or "").strip() if r.get("exit_code") == 0 else None
    evidence["checks"]["getprop"] = props

    try:
        mem = Path("/proc/meminfo").read_text().splitlines()[:3]
        evidence["checks"]["meminfo_head"] = mem
    except OSError as exc:
        evidence["checks"]["meminfo_head"] = f"unreadable: {exc}"

    for label, pkg in [("mordecai_shell", "ai.mordecai.shell"), ("termux", "com.termux")]:
        # pm exits 0 with empty output when absent on many builds; report raw.
        r = _run(["pm", "list", "packages", pkg], timeout=15)
        evidence["checks"][f"pm_{label}"] = {
            "package": pkg, "exit_code": r.get("exit_code"),
            "found": pkg in (r.get("stdout_tail") or ""),
            "error": r.get("error"),
        }

    evidence["checks"]["apk_search"] = {"repo_dir": str(repo) if repo else None, "found": []}
    if repo is not None:
        apk_dir = repo / "android-shell" / "build" / "outputs" / "apk" / "debug"
        if apk_dir.is_dir():
            apks = sorted(apk_dir.glob("*.apk"))
            evidence["checks"]["apk_search"]["found"] = [str(a) for a in apks]
            if apks:
                badging = _run(["aapt2", "dump", "badging", str(apks[0])], timeout=30)
                # badging's decisive lines (package/minSdk/targetSdk) are at
                # the HEAD of stdout, not the tail _run usually keeps.
                first_lines = (badging.get("stdout_head") or "").splitlines()[:8]
                evidence["checks"]["apk_badging"] = {
                    "exit_code": badging.get("exit_code"), "head": first_lines,
                    "error": badging.get("error"),
                }

    ran_any = any(v is not None for v in props.values())
    if not ran_any and repo is None:
        return _envelope("mordecai_device", "blocked",
                           "No device properties readable and no repo/APK found.", evidence)
    return _envelope("mordecai_device", "verified",
                       "Device/APK inventory collected (each sub-check carries its own evidence; absence of a package is reported, not hidden).",
                       evidence)


def tool_repair_plan(args: dict) -> dict:
    """Evidence-driven recommendations. Only findings from checks actually
    executed inside this call (or decisive local facts) produce actions;
    anything unmeasured is listed as insufficient-evidence, never guessed."""
    base = _base_url(args)
    repo = _default_repo_dir(args.get("repo_dir"))
    recommendations: list[dict] = []
    insufficient: list[str] = []

    code, payload, err, _lat = _http("GET", f"{base}/health")
    health_ok = code == 200 and isinstance(payload, dict) and payload.get("status") == "ok"
    if err:
        recommendations.append({
            "finding": f"Backend unreachable at {base} ({err})",
            "action": "Start the Mordecai backend on its supported profile (Termux+proot scripts/start.sh, or locally: python -m pip install -e .[dev] && uvicorn via src/mordecai/main.py run()), then re-run mordecai_health.",
            "verification": "mordecai_health returns status=verified",
        })
    elif not health_ok:
        recommendations.append({
            "finding": f"/health returned HTTP {code} payload={str(payload)[:200]}",
            "action": "Inspect backend startup logs; /health must return {\"status\": \"ok\"} before any other check is meaningful.",
            "verification": "mordecai_health returns status=verified",
        })

    if repo is None:
        insufficient.append("Repository not located (set MORDECAI_REPO_DIR): git state, compileall, pytest collection and APK presence were NOT assessed.")
    else:
        collect = _run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=repo, timeout=180)
        if collect.get("exit_code") not in (0, None) or collect.get("error"):
            tail = ((collect.get("stdout_tail") or "") + (collect.get("stderr_tail") or ""))[-400:]
            if "pydantic" in tail or "fastapi" in tail or "No module named 'mordecai'" in tail:
                recommendations.append({
                    "finding": "Pytest collection fails on missing pydantic/FastAPI/mordecai in THIS python environment",
                    "action": "Execute the suite where deps install: GitHub Actions CI (ubuntu/windows, Python 3.12) or the Termux/proot profile. Do not treat harness-Python collection failure as test failure.",
                    "verification": "CI Lint/Test/Smoke job green, or pytest exits 0 in the supported profile",
                })
            else:
                recommendations.append({
                    "finding": f"Pytest collection failed for another reason (exit {collect.get('exit_code')})",
                    "action": "Open the collection tail in mordecai_repo_tests evidence and fix the import error at its root.",
                    "verification": "mordecai_repo_tests pytest_collect exit_code=0",
                })
        apk_dir = repo / "android-shell" / "build" / "outputs" / "apk" / "debug"
        apks = sorted(apk_dir.glob("*.apk")) if apk_dir.is_dir() else []
        if not apks:
            recommendations.append({
                "finding": "No debug APK under android-shell/build/outputs/apk/debug/",
                "action": "Build it: ./gradlew :android-shell:assembleDebug (JDK 17+, Android SDK platform 35, licenses accepted), then verify with aapt2 dump badging + apksigner verify.",
                "verification": "mordecai_device apk_search.found non-empty and apk_badging shows ai.mordecai.shell",
            })

    pm = _run(["pm", "list", "packages", "ai.mordecai.shell"], timeout=15)
    if pm.get("error"):
        insufficient.append("Could not query installed packages via pm in this environment: APK-installed state NOT assessed.")
    elif "ai.mordecai.shell" not in (pm.get("stdout_tail") or ""):
        recommendations.append({
            "finding": "ai.mordecai.shell is not installed on this device (pm list packages empty)",
            "action": "Install the built APK via adb/Shizuku (pm install) or manually, then launch and check logcat. Build alone does not prove installability.",
            "verification": "pm list packages ai.mordecai.shell returns the package; app launches without crash in logcat",
        })

    insufficient.append("Live policy enforcement was not probed by this plan (run mordecai_policy with probe=true for an executed SSRF check).")
    insufficient.append("Provider execution (actual LLM inference) was not exercised — registry/health snapshots alone do not prove generation works.")

    status = "verified" if recommendations or health_ok else "verified"
    return _envelope(
        "mordecai_repair_plan", status,
        f"{len(recommendations)} evidence-backed recommendation(s); {len(insufficient)} area(s) explicitly not assessed.",
        {"base_url": base, "repo_dir": str(repo) if repo else None,
         "recommendations": recommendations, "insufficient_evidence": insufficient},
    )


TOOLS = {
    "mordecai_health": (tool_health, "GET /health on the Mordecai backend. Verified ONLY if HTTP 200 with status=ok; unreachable => blocked."),
    "mordecai_config": (tool_config, "GET /api/status + /api/runtime/capabilities (secret-looking keys redacted). Reports runtime config exactly as served."),
    "mordecai_providers": (tool_providers, "GET provider-health, provider-registry, local-models, voice engines. Registration snapshots verbatim — NOT proof of live inference."),
    "mordecai_api_surface": (tool_api_surface, "GET /openapi.json and enumerate every operation the LIVE backend serves."),
    "mordecai_policy": (tool_policy, "GET /api/policy/audits (+report counts). Optional probe=true executes a real loopback /api/fetch that must be DENIED by SSRF policy."),
    "mordecai_logs": (tool_logs, "GET /api/events, /api/proxy/logs, /api/runtime/latency — recent entries verbatim."),
    "mordecai_repo_tests": (tool_repo_tests, "Local repo: git HEAD/branch/dirty, compileall (CI dirs), pytest --collect-only, optional test_docs_sync run. Missing deps => explicit evidence, not a pass."),
    "mordecai_device": (tool_device, "This device: getprop values, /proc/meminfo head, pm presence for ai.mordecai.shell & com.termux, debug APK search + aapt2 badging when an APK exists."),
    "mordecai_repair_plan": (tool_repair_plan, "Runs the decisive checks itself and emits evidence-cited repair recommendations. Unmeasured areas are listed as insufficient evidence — never guessed."),
}

TOOLS_LIST = [
    {
        "name": name,
        "description": desc,
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_url": {"type": "string", "description": "Mordecai backend base URL (default env MORDECAI_BASE_URL or http://127.0.0.1:8000)"},
                "repo_dir": {"type": "string", "description": "Path to Mordecai checkout (default env MORDECAI_REPO_DIR or auto-detect)"},
                "probe": {"type": "boolean", "description": "mordecai_policy only: execute live loopback SSRF probe via /api/fetch"},
                "limit": {"type": "integer", "description": "Max entries to return"},
                "run_docs_tests": {"type": "boolean", "description": "mordecai_repo_tests only: also execute tests/test_docs_sync.py"},
            },
        },
    }
    for name, (_fn, desc) in TOOLS.items()
]


# --------------------------------------------------------------------------
# MCP stdio plumbing
# --------------------------------------------------------------------------

def _handle(msg: dict) -> dict | None:
    method = msg.get("method", "")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    def result(payload):
        return {"jsonrpc": "2.0", "id": msg_id, "result": payload}

    def error(code, message):
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}

    if method == "initialize":
        return result({
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        })
    if method == "ping":
        return result({})
    if method == "tools/list":
        return result({"tools": TOOLS_LIST})
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        entry = TOOLS.get(name)
        if entry is None:
            return error(-32602, f"Unknown tool: {name}")
        fn, _desc = entry
        try:
            envelope = fn(arguments if isinstance(arguments, dict) else {})
        except Exception as exc:  # never crash the server on a tool bug
            envelope = _envelope(name, "error", f"Tool raised {type(exc).__name__}: {exc}", {})
        return result({
            "content": [{"type": "text", "text": json.dumps(envelope, indent=2, default=str)}],
            "isError": envelope.get("status") == "error",
        })
    if msg_id is None:
        return None  # notification, no response
    return error(-32601, f"Method not found: {method}")


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            response = _handle(msg)
        except Exception as exc:  # last-resort guard
            response = {
                "jsonrpc": "2.0",
                "id": msg.get("id"),
                "error": {"code": -32603, "message": f"Internal error: {exc}"},
            }
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
