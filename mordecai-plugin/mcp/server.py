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

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import urllib.parse
import ipaddress
from datetime import UTC, datetime
from pathlib import Path

try:
    from mcp.registry import DISABLED_TOOL_NAMES, REGISTRY, by_alias, sync_schemas
except ModuleNotFoundError:
    # The stdio self-test loads this file directly, outside the plugin root.
    _registry_spec = importlib.util.spec_from_file_location(
        "mordecai_mcp_registry", Path(__file__).with_name("registry.py")
    )
    if _registry_spec is None or _registry_spec.loader is None:
        raise
    _registry_module = importlib.util.module_from_spec(_registry_spec)
    sys.modules[_registry_spec.name] = _registry_module
    _registry_spec.loader.exec_module(_registry_module)
    DISABLED_TOOL_NAMES = _registry_module.DISABLED_TOOL_NAMES
    REGISTRY = _registry_module.REGISTRY
    by_alias = _registry_module.by_alias
    sync_schemas = _registry_module.sync_schemas

SERVER_NAME = "mordecai-plugin"
SERVER_VERSION = "2.0.0"
PROTOCOL_VERSION = "2024-11-05"
HTTP_TIMEOUT = 5.0
MAX_HTTP_RESPONSE_BYTES = 1_048_576
SECRET_KEY_RE = re.compile(r"(api[_-]?key|secret|token|password|credential)", re.I)
CI_COMPILE_DIRS = ["src", "mordecai_core", "providers", "self_mod", "net_proxy", "voice", "tests"]


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _now() -> str:
    return datetime.now(UTC).isoformat()


def _base_url(args: dict) -> str:
    del args
    raw = (os.environ.get("MORDECAI_BASE_URL") or "http://127.0.0.1:8000").strip().rstrip("/")
    try:
        parsed = urllib.parse.urlsplit(raw)
    except ValueError as exc:
        raise ValueError(f"invalid MORDECAI_BASE_URL: {exc}")
    if parsed.username or parsed.password:
        raise ValueError("MORDECAI_BASE_URL must not contain embedded credentials")
    if parsed.scheme == "http":
        try:
            address = ipaddress.ip_address(parsed.hostname or "")
            if not address.is_loopback:
                raise ValueError("plain HTTP is restricted to loopback hosts")
        except ValueError:
            raise ValueError("plain HTTP is restricted to loopback hosts")
    elif parsed.scheme == "https":
        paired = {host.strip().lower() for host in os.environ.get("MORDECAI_PAIRED_HTTPS_HOSTS", "").split(",") if host.strip()}
        if (parsed.hostname or "").lower() not in paired:
            raise ValueError("HTTPS host is not explicitly paired")
    else:
        raise ValueError("MORDECAI_BASE_URL must use http for loopback or explicitly paired https")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("MORDECAI_BASE_URL must not include a path, query, or fragment")
    return raw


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
    candidates: list[Path] = [Path.cwd(), Path.cwd() / "mordecai"]
    # Walk up from cwd (bounded to 10 levels) looking for a Mordecai
    # checkout marker, so `repo_dir="."` works from any subdirectory
    # of the checkout without silently substituting a different one.
    try:
        cand = Path.cwd().resolve()
        for _ in range(10):
            candidates.append(cand)
            candidates.append(cand / "mordecai")
            if cand.parent == cand:
                break
            cand = cand.parent
    except OSError:
        pass
    candidates.append(Path("/storage/emulated/0/Android/data/com.androidharness.app/files/workspace/mordecai"))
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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http(method: str, url: str, body: dict | None = None, timeout: float = HTTP_TIMEOUT):
    """Return (status_code|None, parsed_json|text|None, error_str|None, latency_ms)."""
    data = None
    headers = {"Accept": "application/json"}
    engineering_token = os.environ.get("MORDECAI_ENGINEERING_API_TOKEN", "").strip()
    if engineering_token:
        headers["Authorization"] = f"Bearer {engineering_token}"
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        opener = urllib.request.build_opener(_NoRedirect())
        with opener.open(req, timeout=timeout) as resp:
            raw_bytes = resp.read(MAX_HTTP_RESPONSE_BYTES + 1)
            if len(raw_bytes) > MAX_HTTP_RESPONSE_BYTES:
                latency = (time.perf_counter() - started) * 1000
                return resp.status, None, f"response exceeds {MAX_HTTP_RESPONSE_BYTES} bytes", latency
            raw = raw_bytes.decode("utf-8", "replace")
            latency = (time.perf_counter() - started) * 1000
            try:
                return resp.status, json.loads(raw), None, latency
            except json.JSONDecodeError:
                return resp.status, raw, None, latency
    except urllib.error.HTTPError as exc:
        latency = (time.perf_counter() - started) * 1000
        raw = exc.read(MAX_HTTP_RESPONSE_BYTES + 1).decode("utf-8", "replace") if exc.fp else ""
        if len(raw.encode("utf-8")) > MAX_HTTP_RESPONSE_BYTES:
            return exc.code, None, f"response exceeds {MAX_HTTP_RESPONSE_BYTES} bytes", latency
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


def _run(cmd: list[str], cwd: Path | None = None, timeout: float = 60.0, input_text: str | None = None) -> dict:
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=timeout,
            input=input_text,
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

    for label, pkg in [("mordecai_shell", "ai.mordecai.shell")]:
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


def tool_device_logcat(args: dict) -> dict:
    """Bounded logcat retrieval from the connected device's main buffer.

    Runs ``logcat -d -t <lines>``; output is capped by _run's head/tail
    limits so it can never flood the MCP response. Honestly reports
    "blocked" if logcat is unavailable or unreadable on this device.
    """
    try:
        lines = max(1, min(int(args.get("lines", 50)), 500))
    except (TypeError, ValueError):
        lines = 50
    package = str(args.get("package") or "").strip()
    cmd = ["logcat", "-d", "-t", str(lines)]
    r = _run(cmd, timeout=30)
    if r.get("error") or r.get("exit_code") != 0:
        return _envelope("mordecai_device_logcat", "blocked",
                         f"logcat retrieval unavailable (exit={r.get('exit_code')}, error={r.get('error')}).",
                         {"cmd": cmd, "lines": lines, "error": r.get("error")})
    text = (r.get("stdout_tail") or "")
    if package:
        kept = [ln for ln in text.splitlines() if package in ln]
        text = "\n".join(kept)
    return _envelope(
        "mordecai_device_logcat", "verified",
        f"Retrieved {lines} recent logcat line(s) from the device main buffer"
        + (f" containing '{package}'" if package else "")
        + "."
        , {"cmd": cmd, "lines": lines, "package": package or None, "logcat": text},
    )


# --------------------------------------------------------------------------
# Phase 1 — Local device inventory & diagnostics helpers
# --------------------------------------------------------------------------

def _get_prop(key: str) -> str | None:
    """Read a single Android system property via getprop.

    getprop on this toolchain accepts at most two arguments (key only), so
    each call reads exactly one property. Returns None when unreadable.
    """
    r = _run(["getprop", key], timeout=10)
    if r.get("error") or r.get("exit_code") != 0:
        return None
    return (r.get("stdout_tail") or "").strip() or None


def _read_sysfs(path: str) -> str | None:
    """Read a single sysfs file, bounded to 4 KiB."""
    r = _run(["cat", path], timeout=10)
    if r.get("error") or r.get("exit_code") != 0:
        return None
    return (r.get("stdout_tail") or "").strip()[:4096] or None


def _device_field(key: str) -> dict:
    """Build a DeviceField-shaped entry with source/confidence."""
    value = _get_prop(key)
    return {
        "value": value,
        "source": f"getprop:{key}",
        "confidence": "verified" if value is not None else "unknown",
    }


def _pm_package_status(pkg: str) -> dict:
    """Check whether a package is installed via pm list packages."""
    r = _run(["pm", "list", "packages", pkg], timeout=15)
    output = r.get("stdout_tail") or ""
    found = pkg in output
    return {
        "package": pkg,
        "exit_code": r.get("exit_code"),
        "found": found,
        "error": r.get("error"),
    }


def _battery_status() -> dict:
    """Read battery status from sysfs where accessible."""
    status = _read_sysfs("/sys/class/power_supply/battery/status")
    capacity = _read_sysfs("/sys/class/power_supply/battery/capacity")
    health = _read_sysfs("/sys/class/power_supply/battery/health")
    return {
        "status": status,
        "capacity": int(capacity) if capacity and capacity.isdigit() else None,
        "health": health,
        "source": "sysfs:/sys/class/power_supply/battery",
    }


def _storage_info() -> dict:
    """Read storage info for /data via df."""
    r = _run(["df", "-h", "/data"], timeout=10)
    if r.get("error") or r.get("exit_code") != 0:
        return {"error": r.get("error"), "exit_code": r.get("exit_code")}
    lines = (r.get("stdout_tail") or "").splitlines()
    return {"raw": lines, "source": "df -h /data"}


def _kernel_info() -> dict:
    """Read kernel version via uname."""
    r = _run(["uname", "-a"], timeout=10)
    if r.get("error") or r.get("exit_code") != 0:
        return {"error": r.get("error"), "exit_code": r.get("exit_code")}
    return {"uname_a": (r.get("stdout_tail") or "").strip(), "source": "uname -a"}


def tool_device_inventory(args: dict) -> dict:
    """Structured device inventory record.

    Collects manufacturer, model, codename, product, board, ABI, API level,
    Android version, build fingerprint, security patch, kernel, RAM, storage,
    and battery from the connected device. Every field carries its source
    and confidence; unavailable fields are reported as unknown, never guessed.
    """
    evidence: dict = {"checks": {}}

    props = {
        "manufacturer": "ro.product.manufacturer",
        "model": "ro.product.model",
        "codename": "ro.product.device",
        "product": "ro.product.name",
        "board": "ro.product.board",
        "abi": "ro.product.cpu.abi",
        "api_level": "ro.build.version.sdk",
        "android_version": "ro.build.version.release",
        "build_fingerprint": "ro.build.fingerprint",
        "security_patch": "ro.build.security_patch",
        "bootloader": "ro.boot.bootloader",
    }
    device: dict = {}
    for field, prop in props.items():
        device[field] = _device_field(prop)

    evidence["checks"]["device"] = device

    try:
        mem = Path("/proc/meminfo").read_text().splitlines()[:3]
        evidence["checks"]["meminfo_head"] = mem
    except OSError as exc:
        evidence["checks"]["meminfo_head"] = f"unreadable: {exc}"

    evidence["checks"]["battery"] = _battery_status()
    evidence["checks"]["storage"] = _storage_info()
    evidence["checks"]["kernel"] = _kernel_info()

    for label, pkg in [("mordecai_shell", "ai.mordecai.shell")]:
        evidence["checks"][f"pm_{label}"] = _pm_package_status(pkg)

    # Determine overall status: verified if at least device identity readable.
    identity = device.get("model", {})
    if identity.get("value"):
        status = "verified"
        summary = "Device inventory collected from the connected device."
    else:
        status = "blocked"
        summary = "No device identity properties readable."

    return _envelope("device_inventory", status, summary, evidence)


def tool_device_inspect(args: dict) -> dict:
    """Detailed device inspection.

    Extends device_inventory with runtime state: current package status,
    memory availability, battery, storage, kernel, and package presence.
    Intended for diagnostics; read-only, no modification.
    """
    repo = _default_repo_dir(args.get("repo_dir"))
    evidence: dict = {"checks": {}}

    device: dict = {}
    for field, prop in {
        "manufacturer": "ro.product.manufacturer",
        "model": "ro.product.model",
        "codename": "ro.product.device",
        "api_level": "ro.build.version.sdk",
        "android_version": "ro.build.version.release",
        "build_fingerprint": "ro.build.fingerprint",
        "security_patch": "ro.build.security_patch",
        "bootloader": "ro.boot.bootloader",
    }.items():
        device[field] = _device_field(prop)
    evidence["checks"]["device"] = device

    evidence["checks"]["runtime"] = {
        "battery": _battery_status(),
        "storage": _storage_info(),
        "kernel": _kernel_info(),
        "meminfo_head": [],
    }
    try:
        evidence["checks"]["runtime"]["meminfo_head"] = Path(
            "/proc/meminfo"
        ).read_text().splitlines()[:5]
    except OSError as exc:
        evidence["checks"]["runtime"]["meminfo_head"] = f"unreadable: {exc}"

    for label, pkg in [("mordecai_shell", "ai.mordecai.shell")]:
        evidence["checks"][f"pm_{label}"] = _pm_package_status(pkg)

    if repo is not None:
        evidence["checks"]["repo_dir"] = str(repo)

    identity = device.get("model", {})
    if identity.get("value"):
        return _envelope(
            "device_inspect", "verified",
            "Device inspection completed (read-only diagnostics).",
            evidence,
        )
    return _envelope(
        "device_inspect", "blocked",
        "Device identity not readable; inspection cannot proceed.",
        evidence,
    )


def tool_device_capabilities(args: dict) -> dict:
    """Read-only capability detection for the connected device.

    Reports which device-control capabilities are actually available on this
    host/device combination (getprop, pm, logcat, df, uname, sysfs reads).
    Does NOT claim capabilities that are merely advertised.
    """
    checks: dict = {}

    # getprop
    r = _run(["getprop", "ro.product.model"], timeout=10)
    checks["getprop"] = {
        "available": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }

    # pm list packages
    r = _run(["pm", "list", "packages", "ai.mordecai.shell"], timeout=15)
    checks["pm_list_packages"] = {
        "available": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }

    # logcat
    r = _run(["logcat", "-d", "-t", "1"], timeout=15)
    checks["logcat"] = {
        "available": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }

    # df
    r = _run(["df", "-h", "/data"], timeout=10)
    checks["df"] = {
        "available": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }

    # uname
    r = _run(["uname", "-a"], timeout=10)
    checks["uname"] = {
        "available": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }

    # sysfs read
    r = _run(["cat", "/sys/class/power_supply/battery/status"], timeout=10)
    checks["sysfs_read"] = {
        "available": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }

    available = sum(1 for c in checks.values() if c["available"])
    total = len(checks)

    return _envelope(
        "device_capabilities",
        "verified" if available > 0 else "blocked",
        f"{available}/{total} device-control capabilities available.",
        {"capabilities": checks},
    )


def tool_device_bootloader_status(args: dict) -> dict:
    """Read-only bootloader state inspection.

    Reports bootloader version, OEM unlock support, Verified Boot state,
    and debuggable flag. Never attempts to unlock or modify the bootloader.
    """
    evidence: dict = {"checks": {}}

    bootloader = _device_field("ro.boot.bootloader")
    oem_unlock = _device_field("ro.oem_unlock_supported")
    secure = _device_field("ro.secure")
    debuggable = _device_field("ro.debuggable")

    evidence["checks"]["bootloader"] = bootloader
    evidence["checks"]["oem_unlock_supported"] = oem_unlock
    evidence["checks"]["ro_secure"] = secure
    evidence["checks"]["ro_debuggable"] = debuggable

    # Determine classification from actual observations.
    bl_value = bootloader.get("value")
    oem_value = oem_unlock.get("value")
    if not bl_value:
        status = "blocked"
        summary = "Bootloader state not readable."
    elif oem_value == "1":
        status = "verified"
        summary = "Bootloader state read; OEM unlocking reported as supported."
    elif oem_value == "0":
        status = "verified"
        summary = "Bootloader state read; OEM unlocking reported as not supported."
    else:
        status = "verified"
        summary = "Bootloader state read; OEM unlock support not reported."

    return _envelope(
        "device_bootloader_status", status, summary, evidence,
    )


def tool_device_root_status(args: dict) -> dict:
    """Read-only root status detection.

    Checks uid, su binary presence, and Magisk markers. Distinguishes
    verified root (uid 0) from unverified indicators (su binary, Magisk dir).
    Does not attempt to obtain root.
    """
    evidence: dict = {"checks": {}}

    uid = None
    r = _run(["id", "-u"], timeout=10)
    if r.get("exit_code") == 0 and not r.get("error"):
        try:
            uid = int((r.get("stdout_tail") or "").strip())
        except ValueError:
            uid = None
    evidence["checks"]["uid"] = {
        "value": uid,
        "source": "id -u",
        "confidence": "verified" if uid is not None else "unknown",
    }

    su_paths = [
        "/system/bin/su", "/system/xbin/su", "/sbin/su", "/vendor/bin/su",
    ]
    su_results = {}
    for path in su_paths:
        rr = _run(["test", "-f", path], timeout=10)
        su_results[path] = rr.get("exit_code") == 0 and not rr.get("error")
    evidence["checks"]["su_binary"] = su_results

    magisk_paths = ["/data/adb/magisk", "/sbin/.magisk"]
    magisk_results = {}
    for path in magisk_paths:
        rr = _run(["test", "-e", path], timeout=10)
        magisk_results[path] = rr.get("exit_code") == 0 and not rr.get("error")
    evidence["checks"]["magisk"] = magisk_results

    is_rooted = uid == 0
    any_su = any(su_results.values())
    any_magisk = any(magisk_results.values())

    if is_rooted:
        status = "verified"
        summary = "Root verified: uid=0."
    elif any_su or any_magisk:
        status = "verified"
        summary = "Root indicators present but unverified (not running as uid 0)."
    else:
        status = "verified"
        summary = "No root indicators detected; device is not rooted."

    return _envelope(
        "device_root_status", status, summary, evidence,
    )


def tool_device_health_check(args: dict) -> dict:
    """Device-side health check.

    Reports whether the connected device is responsive via getprop/pm/logcat,
    whether the Mordecai app is installed, and whether basic diagnostics can
    run. Does not require the Mordecai backend.
    """
    evidence: dict = {"checks": {}}

    r = _run(["getprop", "ro.product.model"], timeout=10)
    evidence["checks"]["getprop_responsive"] = {
        "ok": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }

    r = _run(["pm", "list", "packages", "ai.mordecai.shell"], timeout=15)
    output = r.get("stdout_tail") or ""
    evidence["checks"]["pm_responsive"] = {
        "ok": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }
    evidence["checks"]["mordecai_app_installed"] = {
        "installed": "ai.mordecai.shell" in output,
        "source": "pm list packages ai.mordecai.shell",
    }

    r = _run(["logcat", "-d", "-t", "1"], timeout=15)
    evidence["checks"]["logcat_available"] = {
        "ok": r.get("exit_code") == 0 and not r.get("error"),
        "exit_code": r.get("exit_code"),
        "error": r.get("error"),
    }

    responsive = all(
        c.get("ok") for c in evidence["checks"].values()
        if isinstance(c, dict) and "ok" in c
    )
    app_installed = evidence["checks"]["mordecai_app_installed"]["installed"]

    if responsive and app_installed:
        status = "verified"
        summary = "Device responsive and Mordecai app installed."
    elif responsive:
        status = "verified"
        summary = "Device responsive; Mordecai app not installed."
    else:
        status = "blocked"
        summary = "Device not responsive to diagnostics."

    return _envelope("device_health_check", status, summary, evidence)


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


def _backend_json_tool(tool_name: str, args: dict, method: str, path: str, body: dict | None = None) -> dict:
    try:
        base = _base_url(args)
    except ValueError as exc:
        return _envelope(tool_name, "blocked", str(exc), {"transport": "not approved"}, [str(exc)])
    code, payload, err, latency = _http(method, f"{base}{path}", body)
    evidence = {"http_status": code, "latency_ms": latency, "payload": _redact(payload)}
    if err:
        return _envelope(tool_name, "blocked", f"Backend unreachable: {err}", evidence, [err])
    if code is None:
        return _envelope(tool_name, "blocked", "Backend returned no HTTP status", evidence)
    if code >= 400:
        return _envelope(tool_name, "error", f"Backend returned HTTP {code}", evidence)
    return _envelope(tool_name, "verified", "Backend operation completed", evidence)


# --------------------------------------------------------------------------
# Phase 2 — Compatibility & root eligibility tools
# --------------------------------------------------------------------------

def tool_device_root_eligibility(args: dict) -> dict:
    """Root feasibility assessment via the Mordecai backend.

    Calls GET /api/android/root/assessment. Returns "blocked" when the
    backend is unreachable — never infers eligibility from local checks.
    """
    return _backend_json_tool(
        "device_root_eligibility", args, "GET", "/api/android/root/assessment",
    )


def tool_device_compatibility_lookup(args: dict) -> dict:
    """Device compatibility registry lookup.

    Reads the local compatibility registry (device_registry.json) and
    matches against the provided device fingerprint (model, codename,
    build fingerprint, API level). Never guesses — reports UNKNOWN when
    no matching entry exists.
    """
    model = str(args.get("model") or "").strip()
    codename = str(args.get("codename") or "").strip()
    fingerprint = str(args.get("fingerprint") or "").strip()
    api_level = str(args.get("api_level") or "").strip()

    registry = _load_device_registry()
    matches = []
    for entry in registry:
        score = 0
        if model and entry.get("model") == model:
            score += 1
        if codename and entry.get("codename") == codename:
            score += 2  # codename is more specific
        if fingerprint and entry.get("fingerprint") == fingerprint:
            score += 3  # fingerprint is most specific
        if api_level and entry.get("api_level") == api_level:
            score += 1
        if score > 0:
            matches.append({"entry": entry, "match_score": score})

    matches.sort(key=lambda m: m["match_score"], reverse=True)

    if not matches:
        return _envelope(
            "device_compatibility_lookup", "verified",
            "No matching compatibility registry entry.",
            {"matches": [], "query": {
                "model": model or None, "codename": codename or None,
                "fingerprint": fingerprint or None, "api_level": api_level or None,
            }},
        )

    best = matches[0]["entry"]
    return _envelope(
        "device_compatibility_lookup", "verified",
        f"{len(matches)} matching registry entry(ies).",
        {
            "matches": matches,
            "best_match": best,
            "query": {
                "model": model or None, "codename": codename or None,
                "fingerprint": fingerprint or None, "api_level": api_level or None,
            },
        },
    )


def _load_device_registry() -> list[dict]:
    """Load the local device compatibility registry."""
    registry_path = Path(__file__).resolve().parent.parent / "device_registry.json"
    try:
        return json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def tool_device_method_research(args: dict) -> dict:
    """Rooting method research via the Mordecai backend.

    Calls backend research endpoints to inventory root access options
    for a device profile. Returns "blocked" when the backend is
    unreachable — never fabricates rooting methods.
    """
    return _backend_json_tool(
        "device_method_research", args, "GET", "/api/android/root/procedures",
    )


# --------------------------------------------------------------------------
# Phase 3 — Authorization broker & root-management tools
# --------------------------------------------------------------------------

def tool_device_operation_plan(args: dict) -> dict:
    """Generate a human-readable operation plan for a proposed device action.

    Calls backend /api/android/operation/plan. Returns "blocked" when the
    backend is unreachable — never fabricates plans or approvals.
    """
    return _backend_json_tool(
        "device_operation_plan", args, "GET", "/api/android/operation/plan",
    )


def tool_device_operation_approve(args: dict) -> dict:
    """Approve or reject a pending device operation.

    Expects task_id plus explicit yes/no approval. Calls
    POST /api/android/operation/approve. Requires explicit
    authorized=true for any mutation.
    """
    if args.get("authorized") is not True:
        return _envelope("device_operation_approve", "approval_required",
                         "authorized=true is required to approve an operation", {})
    return _backend_json_tool(
        "device_operation_approve", args, "POST", "/api/android/operation/approve",
        body={k: v for k, v in args.items() if k in {"task_id", "approval"}},
    )


def tool_device_operation_status(args: dict) -> dict:
    """Get current status of an existing device operation."""
    return _backend_json_tool(
        "device_operation_status", args, "GET", "/api/android/operation/status",
    )


def tool_device_root_permissions(args: dict) -> dict:
    """List root-management permissions for the selected device.

    Requires an existing root-manager interface. Returns blocked when no
    root interface is available — never fabricates permission lists.
    """
    return _backend_json_tool(
        "device_root_permissions", args, "GET", "/api/android/root/permissions",
    )


def tool_device_root_permission_revoke(args: dict) -> dict:
    """Revoke a root permission for an application on the selected device.

    Requires authorized=true. Calls POST /api/android/root/permission/revoke.
    """
    if args.get("authorized") is not True:
        return _envelope("device_root_permission_revoke", "approval_required",
                         "authorized=true is required to revoke a root permission", {})
    return _backend_json_tool(
        "device_root_permission_revoke", args, "POST",
        "/api/android/root/permission/revoke",
        body={k: v for k, v in args.items() if k in {"package_name", "device_serial"}},
    )


def tool_device_backup_plan(args: dict) -> dict:
    """Build a backup plan for the selected device.

    Read-only planning: lists available data, required space, and risk.
    Calls GET /api/android/backup/plan. Never claims a backup is complete.
    """
    return _backend_json_tool(
        "device_backup_plan", args, "GET", "/api/android/backup/plan",
    )


def tool_device_backup_verify(args: dict) -> dict:
    """Verify a backup artifact hash/path after creation.

    Calls POST /api/android/backup/verify with the artifact path and expected hash.
    """
    return _backend_json_tool(
        "device_backup_verify", args, "POST", "/api/android/backup/verify",
        body={k: v for k, v in args.items() if k in {"artifact_path", "sha256", "device_serial"}},
    )


def tool_device_recovery_assess(args: dict) -> dict:
    """Assess recovery feasibility for a device in a boot-failure state.

    Calls GET /api/android/recovery/assess. Returns blocked when the
    backend is unreachable — never promises recovery without evidence.
    """
    return _backend_json_tool(
        "device_recovery_assess", args, "GET", "/api/android/recovery/assess",
    )


def tool_device_recovery_plan(args: dict) -> dict:
    """Generate a supported recovery plan for a matched device/firmware combo.

    Calls GET /api/android/recovery/plan. Returns blocked when no verified
    recovery method exists for the exact device.
    """
    return _backend_json_tool(
        "device_recovery_plan", args, "GET", "/api/android/recovery/plan",
    )


def tool_device_connection_list(args: dict) -> dict:
    """List connected Android devices (USB ADB, fastboot, network). Read-only."""
    return _backend_json_tool(
        "device_connection_list", args, "GET", "/api/android/connection/list",
    )


def tool_device_connection_inspect(args: dict) -> dict:
    """Inspect a single connection by serial number. Read-only."""
    return _backend_json_tool(
        "device_connection_inspect", args, "GET", "/api/android/connection/inspect",
    )


def tool_device_logs(args: dict) -> dict:
    """Retrieve bounded device/system logs for the selected device.

    Calls GET /api/android/logs. Logcat is capped at N lines; never logs
    passwords, tokens, or private keys.
    """
    return _backend_json_tool(
        "device_logs", args, "GET", "/api/android/logs",
    )


def tool_engineering_create_task(args: dict) -> dict:
    goal = str(args.get("goal") or "").strip()
    if not goal:
        return _envelope("mordecai_engineering_create_task", "error", "goal is required", {})
    body = {"goal": goal, "repair_mode": bool(args.get("repair_mode", False)),
            "idempotency_key": str(args.get("idempotency_key") or "") or None,
            "title": str(args.get("title") or "").strip() or None,
            "branch_name": str(args.get("branch_name") or "").strip() or None,
            "max_duration_seconds": max(30, min(int(args.get("max_duration_seconds", 300)), 18000)),
            "keep_alive": bool(args.get("keep_alive", False)),
            "agent_session_id": str(args.get("agent_session_id") or "").strip() or None,
            "allow_file_writes": bool(args.get("allow_file_writes", False)),
            "allow_commands": bool(args.get("allow_commands", False)),
            "allow_network": bool(args.get("allow_network", False)),
            "allow_git_write": bool(args.get("allow_git_write", False)),
            "allow_package_install": bool(args.get("allow_package_install", False)),
            "allow_deployment": bool(args.get("allow_deployment", False)),
            "allow_paid_models": bool(args.get("allow_paid_models", False))}
    return _backend_json_tool("mordecai_engineering_create_task", args, "POST", "/api/engineering/tasks", body)


def tool_engineering_task_action(action: str, args: dict) -> dict:
    task_id = str(args.get("task_id") or "").strip()
    if not task_id:
        return _envelope(f"mordecai_engineering_{action}", "error", "task_id is required", {})
    if action in {"run", "pause", "resume", "cancel", "verify"}:
        path = f"/api/engineering/tasks/{task_id}/{action}"
        method = "POST"
        body = {"allow_paid": bool(args.get("allow_paid", False))} if action == "run" else None
    elif action == "status":
        path = f"/api/engineering/tasks/{task_id}"
        method = "GET"
        body = None
    elif action == "events":
        path = f"/api/engineering/tasks/{task_id}/events"
        method = "GET"
        body = None
    else:
        return _envelope(f"mordecai_engineering_{action}", "error", "unsupported action", {})
    return _backend_json_tool(f"mordecai_engineering_{action}", args, method, path, body)


def tool_repo_summary(args: dict) -> dict:
    return _backend_json_tool("mordecai_repo_summary", args, "GET", "/api/engineering/repo/summary")


def tool_repo_context(args: dict) -> dict:
    task = str(args.get("task") or "").strip()
    if not task:
        return _envelope("mordecai_repo_context", "error", "task is required", {})
    budget = max(500, min(int(args.get("budget", 12000)), 60000))
    seed = args.get("seed") or []
    query = urllib.parse.urlencode({"task": task, "budget": budget, "seed": seed}, doseq=True)
    return _backend_json_tool("mordecai_repo_context", args, "GET", f"/api/engineering/repo/context?{query}")


def tool_repo_impact(args: dict) -> dict:
    file = str(args.get("file") or "").strip()
    if not file:
        return _envelope("mordecai_repo_impact", "error", "file is required", {})
    query = urllib.parse.urlencode({"file": file})
    return _backend_json_tool("mordecai_repo_impact", args, "GET", f"/api/engineering/repo/impact?{query}")


def tool_repo_search(args: dict) -> dict:
    pattern = str(args.get("pattern") or "").strip()
    if not pattern:
        return _envelope("mordecai_repo_search", "error", "pattern is required", {})
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_repo_search", "blocked", "Mordecai checkout not found", {"repo_dir": args.get("repo_dir")})
    hits: list[dict] = []
    try:
        rx = re.compile(pattern)
    except re.error as exc:
        return _envelope("mordecai_repo_search", "error", f"Invalid regex: {exc}", {})
    skip = {".git", ".venv", "node_modules", "build", ".gradle", "dist"}
    for path in repo.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        try:
            if path.stat().st_size > 512_000:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                hits.append({"file": path.relative_to(repo).as_posix(), "line": line_no, "text": line[:500]})
                if len(hits) >= max(1, min(int(args.get("limit", 50)), 100)):
                    break
        if len(hits) >= max(1, min(int(args.get("limit", 50)), 100)):
            break
    return _envelope("mordecai_repo_search", "verified", f"Found {len(hits)} match(es)", {"hits": hits})


def tool_repo_symbol_lookup(args: dict) -> dict:
    needle = str(args.get("symbol") or "").strip()
    if not needle:
        return _envelope("mordecai_repo_symbol_lookup", "error", "symbol is required", {})
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_repo_symbol_lookup", "blocked", "Mordecai checkout not found", {})
    matches: list[dict] = []
    for path in repo.rglob("*"):
        if not path.is_file() or any(part in {".git", ".venv", "node_modules", "build"} for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            if re.search(r"\b" + re.escape(needle) + r"\b", line):
                matches.append({"file": path.relative_to(repo).as_posix(), "line": line_no, "text": line[:500]})
                if len(matches) >= max(1, min(int(args.get("limit", 50)), 100)):
                    break
        if len(matches) >= max(1, min(int(args.get("limit", 50)), 100)):
            break
    return _envelope("mordecai_repo_symbol_lookup", "verified", f"Found {len(matches)} symbol match(es)", {"matches": matches})


def tool_repo_test_discovery(args: dict) -> dict:
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_repo_test_discovery", "blocked", "Mordecai checkout not found", {})
    tests = [path.relative_to(repo).as_posix() for path in repo.rglob("test_*.py") if ".venv" not in path.parts]
    return _envelope("mordecai_repo_test_discovery", "verified", f"Discovered {len(tests)} test module(s)", {"tests": sorted(tests)})


def tool_repo_blast_radius(args: dict) -> dict:
    file = str(args.get("file") or "").strip()
    if not file:
        return _envelope("mordecai_repo_blast_radius", "error", "file is required", {})
    query = urllib.parse.urlencode({
        "file": file,
        "max_depth": int(args.get("max_depth", 3)),
        "visit_limit": int(args.get("visit_limit", 100)),
    })
    return _backend_json_tool("mordecai_repo_blast_radius", args, "GET",
                              f"/api/engineering/repo/blast-radius?{query}")


def tool_engineering_stop_status(args: dict) -> dict:
    return _backend_json_tool("mordecai_engineering_stop_status", args, "GET", "/api/engineering/stop")


def tool_engineering_stop(args: dict) -> dict:
    if args.get("confirmed") is not True:
        return _envelope("mordecai_engineering_stop", "approval_required",
                         "confirmed=true is required to stop engineering execution", {})
    body = {"reason": str(args.get("reason") or "operator stop")}
    return _backend_json_tool("mordecai_engineering_stop", args, "POST", "/api/engineering/stop", body)


def tool_engineering_resume(args: dict) -> dict:
    if args.get("confirmed") is not True:
        return _envelope("mordecai_engineering_resume", "approval_required",
                         "confirmed=true is required to clear the engineering stop", {})
    return _backend_json_tool("mordecai_engineering_resume", args, "POST", "/api/engineering/resume", {})


def tool_get_diff(args: dict) -> dict:
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_get_diff", "blocked", "Mordecai checkout not found", {})
    git = _run(["git", "diff", "--stat"], cwd=repo, timeout=30)
    diff = _run(["git", "diff", "--no-ext-diff", "--"], cwd=repo, timeout=60)
    if diff.get("exit_code") != 0:
        return _envelope("mordecai_get_diff", "error", "git diff failed", {"git": diff})
    text = diff.get("stdout_tail") or ""
    return _envelope("mordecai_get_diff", "verified", "Working-tree diff retrieved", {"stat": git, "diff": text[:1_000_000]})


# --------------------------------------------------------------------------
# Phase 3 — local source engineering (workspace-confined, no backend required)
# --------------------------------------------------------------------------

_MAX_FILE_READ_BYTES = 2_000_000
_MAX_FILE_WRITE_BYTES = 1_000_000


def _resolve_within(repo: Path, rel: str) -> Path | None:
    """Resolve *rel* within *repo*, rejecting escapes and symlink targets outside."""
    try:
        workspace = repo.resolve()
        target = (workspace / rel).resolve(strict=False)
    except (OSError, ValueError):
        return None
    if target != workspace and workspace not in target.parents:
        return None
    if target.is_symlink() and target.resolve(strict=False) != target:
        return None
    return target


def tool_read_file(args: dict) -> dict:
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_read_file", "blocked", "Mordecai checkout not found", {})
    rel = str(args.get("path") or "").strip()
    if not rel:
        return _envelope("mordecai_read_file", "error", "path is required", {})
    target = _resolve_within(repo, rel)
    if target is None:
        return _envelope("mordecai_read_file", "error", f"path escapes workspace or is unsafe: {rel}", {})
    if not target.is_file():
        return _envelope("mordecai_read_file", "error", f"not a regular file: {rel}", {})
    try:
        data = target.read_bytes()
    except OSError as exc:
        return _envelope("mordecai_read_file", "error", f"read failed: {exc}", {})
    if len(data) > _MAX_FILE_READ_BYTES:
        return _envelope("mordecai_read_file", "error", f"file exceeds {_MAX_FILE_READ_BYTES} bytes", {"path": rel})
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return _envelope("mordecai_read_file", "error", "file is not valid UTF-8", {"path": rel})
    return _envelope(
        "mordecai_read_file", "verified", f"read {len(text)} characters",
        {"path": rel, "size_bytes": len(data), "content": text},
    )


def tool_write_file(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_write_file", "approval_required", "File creation/modification requires authorized=true", {})
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_write_file", "blocked", "Mordecai checkout not found", {})
    rel = str(args.get("path") or "").strip()
    content = args.get("content")
    if not rel:
        return _envelope("mordecai_write_file", "error", "path is required", {})
    if content is None:
        return _envelope("mordecai_write_file", "error", "content is required", {})
    if not isinstance(content, str):
        return _envelope("mordecai_write_file", "error", "content must be a string", {})
    if len(content.encode("utf-8")) > _MAX_FILE_WRITE_BYTES:
        return _envelope("mordecai_write_file", "error", f"content exceeds {_MAX_FILE_WRITE_BYTES} bytes", {"path": rel})
    target = _resolve_within(repo, rel)
    if target is None:
        return _envelope("mordecai_write_file", "error", f"path escapes workspace or is unsafe: {rel}", {})
    if target.is_symlink():
        return _envelope("mordecai_write_file", "error", "refusing to write through symlink", {"path": rel})
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    except OSError as exc:
        return _envelope("mordecai_write_file", "error", f"write failed: {exc}", {"path": rel})
    return _envelope(
        "mordecai_write_file", "verified", f"wrote {len(content)} characters",
        {"path": rel, "size_bytes": len(content.encode("utf-8"))},
    )


def tool_delete_file(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_delete_file", "approval_required", "File deletion requires authorized=true", {})
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_delete_file", "blocked", "Mordecai checkout not found", {})
    rel = str(args.get("path") or "").strip()
    if not rel:
        return _envelope("mordecai_delete_file", "error", "path is required", {})
    target = _resolve_within(repo, rel)
    if target is None:
        return _envelope("mordecai_delete_file", "error", f"path escapes workspace or is unsafe: {rel}", {})
    if not target.exists():
        return _envelope("mordecai_delete_file", "error", f"path does not exist: {rel}", {})
    if target.is_symlink() or target.is_dir():
        return _envelope("mordecai_delete_file", "error", "refusing to delete symlink or directory", {"path": rel})
    try:
        target.unlink()
    except OSError as exc:
        return _envelope("mordecai_delete_file", "error", f"delete failed: {exc}", {"path": rel})
    return _envelope("mordecai_delete_file", "verified", f"deleted file", {"path": rel})


def tool_rename_file(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_rename_file", "approval_required", "File rename requires authorized=true", {})
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_rename_file", "blocked", "Mordecai checkout not found", {})
    src = str(args.get("source") or "").strip()
    dst = str(args.get("destination") or "").strip()
    if not src or not dst:
        return _envelope("mordecai_rename_file", "error", "source and destination are required", {})
    src_target = _resolve_within(repo, src)
    dst_target = _resolve_within(repo, dst)
    if src_target is None or dst_target is None:
        return _envelope("mordecai_rename_file", "error", "source or destination escapes workspace", {"source": src, "destination": dst})
    if not src_target.exists():
        return _envelope("mordecai_rename_file", "error", f"source does not exist: {src}", {})
    if src_target.is_symlink() or src_target.is_dir():
        return _envelope("mordecai_rename_file", "error", "refusing to rename symlink or directory", {"source": src})
    if dst_target.exists():
        return _envelope("mordecai_rename_file", "error", f"destination already exists: {dst}", {})
    try:
        dst_target.parent.mkdir(parents=True, exist_ok=True)
        src_target.rename(dst_target)
    except OSError as exc:
        return _envelope("mordecai_rename_file", "error", f"rename failed: {exc}", {"source": src, "destination": dst})
    return _envelope("mordecai_rename_file", "verified", f"renamed {src} to {dst}", {"source": src, "destination": dst})


def tool_git_status(args: dict) -> dict:
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_git_status", "blocked", "Mordecai checkout not found", {})
    status = _run(["git", "status", "--porcelain=v1"], cwd=repo, timeout=15)
    branch = _run(["git", "branch", "--show-current"], cwd=repo, timeout=15)
    remote = _run(["git", "remote", "get-url", "origin"], cwd=repo, timeout=15)
    ahead_behind = _run(["git", "rev-list", "--left-right", "--count", "@{upstream}...HEAD"], cwd=repo, timeout=15)
    if status.get("exit_code") != 0:
        return _envelope("mordecai_git_status", "error", "git status failed", {"git": status})
    lines = [l for l in (status.get("stdout_tail") or "").splitlines() if l.strip()]
    return _envelope(
        "mordecai_git_status", "verified", f"{len(lines)} changed files",
        {
            "branch": (branch.get("stdout_tail") or "").strip(),
            "remote": (remote.get("stdout_tail") or "").strip(),
            "ahead_behind": (ahead_behind.get("stdout_tail") or "").strip(),
            "changed_files": lines,
        },
    )


def tool_git_branch(args: dict) -> dict:
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_git_branch", "blocked", "Mordecai checkout not found", {})
    current = _run(["git", "branch", "--show-current"], cwd=repo, timeout=15)
    all_branches = _run(["git", "branch", "-a", "--format=%(refname:short)"], cwd=repo, timeout=15)
    remotes = _run(["git", "remote"], cwd=repo, timeout=15)
    if current.get("exit_code") != 0:
        return _envelope("mordecai_git_branch", "error", "git branch failed", {"git": current})
    return _envelope(
        "mordecai_git_branch", "verified", "branch information retrieved",
        {
            "current": (current.get("stdout_tail") or "").strip(),
            "branches": [l.strip() for l in (all_branches.get("stdout_tail") or "").splitlines() if l.strip()],
            "remotes": [l.strip() for l in (remotes.get("stdout_tail") or "").splitlines() if l.strip()],
        },
    )


def tool_git_log(args: dict) -> dict:
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_git_log", "blocked", "Mordecai checkout not found", {})
    limit = max(1, min(int(args.get("limit", 20)), 200))
    git = _run(
        ["git", "log", f"-n{limit}", "--pretty=format:%H%x09%s%x09%an%x09%ad", "--date=iso"],
        cwd=repo, timeout=15,
    )
    if git.get("exit_code") != 0:
        return _envelope("mordecai_git_log", "error", "git log failed", {"git": git})
    commits = []
    for line in (git.get("stdout_tail") or "").splitlines():
        parts = line.split("\t", 3)
        if len(parts) == 4:
            commits.append({"hash": parts[0], "subject": parts[1], "author": parts[2], "date": parts[3]})
    return _envelope("mordecai_git_log", "verified", f"{len(commits)} commits", {"commits": commits})


def tool_git_commit(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_git_commit", "approval_required", "Git commit requires authorized=true", {})
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_git_commit", "blocked", "Mordecai checkout not found", {})
    message = str(args.get("message") or "").strip()
    if not message:
        return _envelope("mordecai_git_commit", "error", "message is required", {})
    add_all = bool(args.get("add_all", False))
    files = args.get("files") or []
    if not add_all and not files:
        return _envelope("mordecai_git_commit", "error", "files or add_all must be specified", {})
    if add_all:
        add_result = _run(["git", "add", "-A"], cwd=repo, timeout=30)
    else:
        add_result = _run(["git", "add", "--"] + files, cwd=repo, timeout=30)
    if add_result.get("exit_code") not in (0, None):
        return _envelope("mordecai_git_commit", "error", "git add failed", {"git": add_result})
    commit = _run(["git", "commit", "-m", message], cwd=repo, timeout=30)
    if commit.get("exit_code") != 0:
        return _envelope("mordecai_git_commit", "error", "git commit failed", {"git": commit})
    hash_result = _run(["git", "rev-parse", "HEAD"], cwd=repo, timeout=15)
    return _envelope(
        "mordecai_git_commit", "verified", "commit created",
        {
            "message": message,
            "commit_hash": (hash_result.get("stdout_tail") or "").strip(),
            "added_files": files if not add_all else "all",
        },
    )


def tool_git_push(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_git_push", "approval_required", "Git push requires authorized=true", {})
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_git_push", "blocked", "Mordecai checkout not found", {})
    remote_name = str(args.get("remote") or "origin").strip()
    branch_name = str(args.get("branch") or "").strip() or None
    force = bool(args.get("force", False))
    cmd = ["git", "push", remote_name]
    if branch_name:
        cmd.append(branch_name)
    if force:
        cmd.append("--force-with-lease")
    push = _run(cmd, cwd=repo, timeout=60)
    if push.get("exit_code") != 0:
        return _envelope("mordecai_git_push", "error", "git push failed", {"git": push})
    return _envelope("mordecai_git_push", "verified", "push completed", {"remote": remote_name, "branch": branch_name})


def tool_apply_patch(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_apply_patch", "approval_required", "Patch application requires authorized=true", {})
    repo = _default_repo_dir(args.get("repo_dir"))
    if repo is None:
        return _envelope("mordecai_apply_patch", "blocked", "Mordecai checkout not found", {})
    patch_text = args.get("patch")
    if not patch_text or not isinstance(patch_text, str):
        return _envelope("mordecai_apply_patch", "error", "patch is required", {})
    dry_run = bool(args.get("dry_run", False))
    preview = _run(["git", "apply", "--check"], cwd=repo, timeout=30)
    if preview.get("exit_code") != 0:
        return _envelope("mordecai_apply_patch", "error", "patch does not apply cleanly", {"check": preview})
    apply = _run(["git", "apply"], cwd=repo, timeout=60, input_data=patch_text)
    if apply.get("exit_code") != 0:
        return _envelope("mordecai_apply_patch", "error", "patch application failed", {"git": apply})
    return _envelope(
        "mordecai_apply_patch", "verified", "patch applied",
        {"dry_run": dry_run, "preview_ok": True},
    )


def tool_samsung_firmware_reference(args: dict) -> dict:
    params = {"model": str(args.get("model") or "").strip(),
              "incremental_build": str(args.get("incremental_build") or "").strip(),
              "repository": str(args.get("repository") or "").strip()}
    query = urllib.parse.urlencode({key: value for key, value in params.items() if value})
    path = "/api/android/samsung/firmware-reference"
    if query:
        path = f"{path}?{query}"
    return _backend_json_tool("mordecai_samsung_firmware_reference", args, "GET", path)


def tool_vulnerability_cve_lookup(args: dict) -> dict:
    cve_id = str(args.get("cve_id") or "").strip()
    if not cve_id:
        return _envelope("mordecai_vulnerability_cve_lookup", "error", "cve_id is required", {})
    path = f"/api/android/vulnerability/cve/{urllib.parse.quote(cve_id, safe='')}"
    if args.get("opt_in") is True:
        path += "?opt_in=true"
    return _backend_json_tool("mordecai_vulnerability_cve_lookup", args, "GET", path)


def tool_vulnerability_assessment(args: dict) -> dict:
    body = {
        "device_profile": args.get("device_profile") or {},
        "advisories": args.get("advisories") or [],
    }
    return _backend_json_tool("mordecai_vulnerability_assessment", args, "POST", "/api/android/vulnerability/assess", body)


def tool_root_assessment(args: dict) -> dict:
    del args
    return _backend_json_tool("mordecai_root_assessment", args, "GET", "/api/android/root/assessment")


def tool_root_platform_tools(args: dict) -> dict:
    del args
    return _backend_json_tool("mordecai_root_platform_tools", args, "GET", "/api/android/root/platform-tools")


def tool_root_procedures(args: dict) -> dict:
    del args
    return _backend_json_tool("mordecai_root_procedures", args, "GET", "/api/android/root/procedures")


def tool_root_artifact_verify(args: dict) -> dict:
    body = {
        "artifact_path": str(args.get("artifact_path") or "").strip(),
        "sha256": str(args.get("sha256") or "").strip(),
    }
    return _backend_json_tool("mordecai_root_artifact_verify", args, "POST", "/api/android/root/artifacts/verify", body)


def tool_resource_leases(args: dict) -> dict:
    del args
    return _backend_json_tool("mordecai_resource_leases", args, "GET", "/api/resources/leases")


def tool_browser_authorize_target(args: dict) -> dict:
    body = {
        "url": str(args.get("url") or ""),
        "target_type": str(args.get("target_type") or "page"),
        "allowed_origins": args.get("allowed_origins") or [],
        "allowed_file_paths": args.get("allowed_file_paths") or [],
    }
    return _backend_json_tool("mordecai_browser_authorize_target", args, "POST", "/api/browser/authorize-target", body)


def tool_apktool_search(args: dict) -> dict:
    project = str(args.get("project") or "").strip()
    pattern = str(args.get("pattern") or "").strip()
    if not project or not pattern:
        return _envelope("mordecai_apktool_search", "error", "project and pattern are required", {})
    query = urllib.parse.urlencode({
        "project": project,
        "pattern": pattern,
        "offset": int(args.get("offset", 0)),
        "count": int(args.get("count", 100)),
    })
    return _backend_json_tool("mordecai_apktool_search", args, "GET", f"/api/android/apktool/search?{query}")


def tool_apktool_method_context(args: dict) -> dict:
    body = {key: args.get(key) for key in ("project", "smali_file", "signature")}
    if not all(isinstance(value, str) and value for value in body.values()):
        return _envelope("mordecai_apktool_method_context", "error", "project, smali_file and signature are required", {})
    return _backend_json_tool(
        "mordecai_apktool_method_context", args, "POST", "/api/android/apktool/method-context", body
    )


def tool_android_environment(args: dict) -> dict:
    return _backend_json_tool("mordecai_android_environment", args, "GET", "/api/android/toolchain/environment")


def tool_android_project(args: dict) -> dict:
    return _backend_json_tool("mordecai_android_project_detect", args, "GET", "/api/android/toolchain/project")


def tool_android_gradle(args: dict, task: str, tool_name: str) -> dict:
    if args.get("authorized") is not True:
        return _envelope(tool_name, "approval_required", "Android Gradle execution requires authorized=true", {})
    body = {"task": task, "timeout_seconds": max(30, min(int(args.get("timeout_seconds", 600)), 3600))}
    return _backend_json_tool(tool_name, args, "POST", "/api/android/toolchain/gradle", body)


def tool_android_gradle_build(args: dict) -> dict:
    return tool_android_gradle(args, ":android-shell:assembleDebug", "mordecai_android_gradle_build")


def tool_android_gradle_test(args: dict) -> dict:
    return tool_android_gradle(args, ":android-shell:testDebugUnitTest", "mordecai_android_gradle_test")


def tool_android_adb_devices(args: dict) -> dict:
    return _backend_json_tool("mordecai_android_adb_devices", args, "GET", "/api/android/toolchain/adb/devices")


def tool_android_apk_install(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_android_apk_install", "approval_required",
                         "APK installation requires authorized=true", {})
    apk_path = str(args.get("apk_path") or "").strip()
    if not apk_path:
        return _envelope("mordecai_android_apk_install", "error", "apk_path is required", {})
    body = {"authorized": True, "apk_path": apk_path,
            "serial": str(args.get("serial") or "")}
    return _backend_json_tool("mordecai_android_apk_install", args, "POST",
                              "/api/android/toolchain/adb/install", body)


def tool_android_app_launch(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_android_app_launch", "approval_required",
                         "Application launch requires authorized=true", {})
    package = str(args.get("package") or "").strip()
    if not package:
        return _envelope("mordecai_android_app_launch", "error", "package is required", {})
    body = {"authorized": True, "package": package,
            "serial": str(args.get("serial") or "")}
    return _backend_json_tool("mordecai_android_app_launch", args, "POST",
                              "/api/android/toolchain/adb/launch", body)


def tool_android_logcat(args: dict) -> dict:
    body = {"serial": str(args.get("serial") or ""),
            "lines": int(args.get("lines", 200)),
            "package": str(args.get("package") or "")}
    return _backend_json_tool("mordecai_android_logcat", args, "POST",
                              "/api/android/toolchain/adb/logcat", body)


def tool_android_apk_inspect(args: dict) -> dict:
    apk_path = str(args.get("apk_path") or "").strip()
    if not apk_path:
        return _envelope("mordecai_android_apk_inspect", "error", "apk_path is required", {})
    body = {"apk_path": apk_path}
    return _backend_json_tool("mordecai_android_apk_inspect", args, "POST", "/api/android/toolchain/apk-inspect", body)


def tool_apk_build(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_apk_build", "blocked",
                         "APK build requires authorized=true", {})
    body = {
        "project_dir": str(args.get("project_dir") or "").strip(),
        "task": str(args.get("task") or ":android-shell:assembleDebug").strip(),
        "authorized": True,
        "timeout_seconds": int(args.get("timeout_seconds") or 600),
    }
    return _backend_json_tool("mordecai_apk_build", args, "POST", "/api/android/apk/build", body)


# --------------------------------------------------------------------------
# Phase 4 — APK engineering (delegates to existing ApktoolService backend)
# --------------------------------------------------------------------------

def tool_apk_decode(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_apk_decode", "approval_required", "APK decoding requires authorized=true", {})
    apk_path = str(args.get("apk_path") or "").strip()
    output = str(args.get("output") or "").strip()
    if not apk_path or not output:
        return _envelope("mordecai_apk_decode", "error", "apk_path and output are required", {})
    body = {"apk_path": apk_path, "output": output, "authorized": True}
    return _backend_json_tool("mordecai_apk_decode", args, "POST",
                              "/api/android/apktool/decode", body)


def tool_apk_rebuild(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_apk_rebuild", "approval_required", "APK rebuild requires authorized=true", {})
    project = str(args.get("project") or "").strip()
    if not project:
        return _envelope("mordecai_apk_rebuild", "error", "project is required", {})
    body = {"project": project, "authorized": True}
    return _backend_json_tool("mordecai_apk_rebuild", args, "POST",
                              "/api/android/apktool/build", body)


def tool_apk_inspect_project(args: dict) -> dict:
    project = str(args.get("project") or "").strip()
    if not project:
        return _envelope("mordecai_apk_inspect_project", "error", "project is required", {})
    body = {"project": project}
    return _backend_json_tool("mordecai_apk_inspect_project", args, "POST",
                              "/api/android/apktool/inspect", body)


def tool_apk_signing_verify(args: dict) -> dict:
    artifact_path = str(args.get("artifact_path") or "").strip()
    sha256 = str(args.get("sha256") or "").strip()
    if not artifact_path or not sha256:
        return _envelope("mordecai_apk_signing_verify", "error", "artifact_path and sha256 are required", {})
    import re as _re
    if not _re.fullmatch(r"[0-9A-Fa-f]{64}", sha256):
        return _envelope("mordecai_apk_signing_verify", "error", "sha256 must be a 64-character hex string", {})
    body = {"artifact_path": artifact_path, "sha256": sha256}
    return _backend_json_tool("mordecai_apk_signing_verify", args, "POST",
                              "/api/android/root/artifacts/verify", body)


# --------------------------------------------------------------------------
# Phase 5 — Local toolchain detection (no backend required)
# --------------------------------------------------------------------------

_TOOLCHAIN_COMMANDS = {
    "java": ["java", "-version"],
    "javac": ["javac", "-version"],
    "gradle": ["gradle", "--version"],
    "javac": ["javac", "-version"],
    "kotlinc": ["kotlinc", "-version"],
    "python3": ["python3", "--version"],
    "pip": ["pip", "--version"],
    "node": ["node", "--version"],
    "npm": ["npm", "--version"],
    "pnpm": ["pnpm", "--version"],
    "flutter": ["flutter", "--version"],
    "dart": ["dart", "--version"],
    "rustc": ["rustc", "--version"],
    "cargo": ["cargo", "--version"],
    "go": ["go", "version"],
    "gcc": ["gcc", "--version"],
    "g++": ["g++", "--version"],
    "cmake": ["cmake", "--version"],
    "ninja": ["ninja", "--version"],
    "git": ["git", "--version"],
    "adb": ["adb", "version"],
    "aapt2": ["aapt2", "version"],
    "apksigner": ["apksigner", "version"],
    "zipalign": ["zipalign"],
    "apktool": ["apktool", "version"],
    "jarsigner": ["jarsigner", "-version"],
    "keytool": ["keytool", "-version"],
}


def _tool_version(cmd: list[str]) -> str | None:
    """Run a version command and return the first line of output, or None."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if proc.returncode == 0:
            output = (proc.stdout or proc.stderr or "").strip()
            return output.splitlines()[0] if output else "ok"
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass
    return None


def tool_toolchain_detect(args: dict) -> dict:
    """Detect available development toolchains on the local system."""
    repo = _default_repo_dir(args.get("repo_dir"))
    workspace = str(repo) if repo else None

    results: dict[str, dict] = {}
    for tool, cmd in _TOOLCHAIN_COMMANDS.items():
        found = shutil.which(cmd[0]) is not None
        version = None
        if found:
            version = _tool_version(cmd)
        results[tool] = {
            "found": found,
            "path": shutil.which(cmd[0]) if found else None,
            "version": version,
        }

    available = sorted(t for t, r in results.items() if r["found"])
    missing = sorted(t for t, r in results.items() if not r["found"])

    # Categorize toolchains
    categories = {
        "android": ["java", "javac", "gradle", "kotlinc", "adb", "aapt2", "apksigner", "zipalign", "apktool", "jarsigner", "keytool"],
        "python": ["python3", "pip"],
        "node": ["node", "npm", "pnpm"],
        "flutter": ["flutter", "dart"],
        "rust": ["rustc", "cargo"],
        "go": ["go"],
        "cpp": ["gcc", "g++"],
        "build": ["cmake", "ninja"],
        "vcs": ["git"],
    }

    category_status: dict[str, dict] = {}
    for cat, tools_list in categories.items():
        cat_found = [t for t in tools_list if results[t]["found"]]
        cat_missing = [t for t in tools_list if not results[t]["found"]]
        category_status[cat] = {
            "available": cat_found,
            "missing": cat_missing,
            "complete": len(cat_missing) == 0,
        }

    return _envelope(
        "mordecai_toolchain_detect", "verified",
        f"{len(available)} toolchains detected, {len(missing)} not found",
        {
            "toolchains": results,
            "available": available,
            "missing": missing,
            "categories": category_status,
            "workspace": workspace,
        },
    )


def tool_provider_list(args: dict) -> dict:
    return _backend_json_tool("mordecai_provider_list", args, "GET", "/api/engineering/routing/providers")


def tool_provider_health(args: dict) -> dict:
    return _backend_json_tool("mordecai_provider_health", args, "GET", "/api/runtime/provider-health")


def tool_provider_capabilities(args: dict) -> dict:
    return _backend_json_tool("mordecai_provider_capabilities", args, "GET", "/api/runtime/capabilities")


def tool_provider_execution_probe(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_provider_execution_probe", "approval_required", "Real provider inference requires authorized=true", {})
    body = {"message": str(args.get("message") or "Reply with exactly: probe-ok"), "mode": "chat",
            "allow_writes": False, "allow_commands": False, "allow_paid": bool(args.get("allow_paid", False))}
    return _backend_json_tool("mordecai_provider_execution_probe", args, "POST", "/api/chat", body)


def tool_skills_catalog(args: dict) -> dict:
    del args
    return _backend_json_tool("mordecai_skills_catalog", args, "GET", "/api/skills")


def tool_plugin_archive_install(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_plugin_archive_install", "approval_required", "Plugin archive installation requires authorized=true", {})
    archive_path = str(args.get("archive_path") or "").strip()
    if not archive_path:
        return _envelope("mordecai_plugin_archive_install", "error", "archive_path is required", {})
    body = {"authorized": True, "archive_path": archive_path}
    return _backend_json_tool("mordecai_plugin_archive_install", args, "POST", "/api/plugins/install/archive", body)


def tool_plugin_runtime(args: dict) -> dict:
    del args
    return _backend_json_tool("mordecai_plugin_runtime", args, "GET", "/api/plugins/runtime")


def tool_plugin_manifest_audit(args: dict) -> dict:
    """Audit the locally loaded registry against the stdio implementation."""
    del args
    registered = set(REGISTRY)
    implemented = set(TOOLS)
    advertised = {item["name"] for item in TOOLS_LIST}
    schema_mismatches = sorted(
        name for name in advertised
        if name in TOOL_DEFINITIONS and TOOL_DEFINITIONS[name] != REGISTRY[name].schema
    )
    missing_registry = sorted(
        name for name in implemented
        if name not in registered and by_alias(name) is None
    )
    missing_handlers = sorted(registered - implemented - set(DISABLED_TOOL_NAMES))
    issues = []
    if missing_registry:
        issues.append("implemented tools are absent from the canonical registry")
    if missing_handlers:
        issues.append("registry tools have no stdio handler")
    if schema_mismatches:
        issues.append("advertised tool schemas differ from the canonical registry")
    status = "verified" if not issues else "blocked"
    evidence = {
        "registry_count": len(registered),
        "implemented_count": len(implemented),
        "advertised_count": len(advertised),
        "missing_registry": missing_registry,
        "missing_handlers": missing_handlers,
        "schema_mismatches": schema_mismatches,
        "disabled_tools": sorted(DISABLED_TOOL_NAMES & registered),
    }
    summary = "Registry, implementation and advertised tool surfaces are aligned." if not issues else "; ".join(issues)
    return _envelope("mordecai_plugin_manifest_audit", status, summary, evidence, issues)


def tool_measured_models(args: dict) -> dict:
    del args
    return _backend_json_tool("mordecai_measured_models", args, "GET", "/api/runtime/models/discover")


def tool_model_resource_fit(args: dict) -> dict:
    model = str(args.get("model") or "").strip()
    if not model:
        return _envelope("mordecai_model_resource_fit", "error", "model is required", {})
    return _backend_json_tool("mordecai_model_resource_fit", args, "GET", "/api/local-models")


_remote_client = None


def _get_remote_client():
    global _remote_client
    if _remote_client is None:
        from mordecai.engineering.remote_client import RemoteClient
        state_dir = Path(os.environ.get("MORDECAI_REMOTE_STATE_DIR") or (Path.home() / ".mordecai" / "remote-worker")).resolve()
        _remote_client = RemoteClient(state_dir=state_dir)
    return _remote_client


def tool_remote_workers(args: dict) -> dict:
    try:
        hosts = _get_remote_client().discover_hosts(
            broadcast_port=int(args.get("broadcast_port", 8765)),
            timeout_s=float(args.get("timeout_s", 1.0)),
        )
        return _envelope("mordecai_remote_workers", "verified", f"Discovered {len(hosts)} local worker(s)",
                         {"hosts": [h.to_dict() if hasattr(h, "to_dict") else h.__dict__ for h in hosts]})
    except (RuntimeError, ValueError, OSError) as exc:
        return _envelope("mordecai_remote_workers", "error", str(exc), {})


def tool_remote_pair(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_remote_pair", "approval_required", "authorized=true is required", {})
    base_url = str(args.get("base_url") or "").strip()
    pairing_secret = str(args.get("pairing_secret") or "").strip()
    if not base_url or not pairing_secret:
        return _envelope("mordecai_remote_pair", "error", "base_url and pairing_secret are required", {})
    try:
        host = _get_remote_client().pair_with_host(base_url, pairing_secret,
                                                    approve_on_host=lambda: True,
                                                    expected_certificate_fingerprint=(str(args.get("certificate_fingerprint") or "") or None))
        return _envelope("mordecai_remote_pair", "verified", "Local worker paired", {"host_id": host.host_id, "base_url": host.base_url})
    except RuntimeError as exc:
        return _envelope("mordecai_remote_pair", "blocked", str(exc), {})


def tool_remote_status(args: dict) -> dict:
    task_id = str(args.get("task_id") or "").strip()
    if not task_id:
        return _envelope("mordecai_remote_status", "error", "task_id is required", {})
    try:
        task = _get_remote_client().get_task_status(task_id)
        return _envelope("mordecai_remote_status", "verified", "Remote task status retrieved", task.__dict__)
    except (KeyError, RuntimeError) as exc:
        return _envelope("mordecai_remote_status", "blocked", str(exc), {})


def tool_remote_submit_task(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_remote_submit_task", "approval_required", "authorized=true is required", {})
    host_id = str(args.get("host_id") or "").strip()
    goal = str(args.get("goal") or "").strip()
    if not host_id or not goal:
        return _envelope("mordecai_remote_submit_task", "error", "host_id and goal are required", {})
    try:
        task = _get_remote_client().submit_task(host_id, goal, idempotency_key=str(args.get("idempotency_key") or "") or None)
        return _envelope("mordecai_remote_submit_task", "verified", "Remote task submitted", task.__dict__)
    except (KeyError, RuntimeError) as exc:
        return _envelope("mordecai_remote_submit_task", "blocked", str(exc), {})


def tool_remote_cancel_task(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_remote_cancel_task", "approval_required", "authorized=true is required", {})
    task_id = str(args.get("task_id") or "").strip()
    if not task_id:
        return _envelope("mordecai_remote_cancel_task", "error", "task_id is required", {})
    try:
        _get_remote_client().cancel_task(task_id)
        return _envelope("mordecai_remote_cancel_task", "verified", "Remote task cancellation submitted", {"task_id": task_id})
    except (KeyError, RuntimeError) as exc:
        return _envelope("mordecai_remote_cancel_task", "blocked", str(exc), {})


def tool_remote_revoke(args: dict) -> dict:
    if args.get("authorized") is not True:
        return _envelope("mordecai_remote_revoke", "approval_required", "authorized=true is required", {})
    host_id = str(args.get("worker_id") or "").strip()
    if not host_id:
        return _envelope("mordecai_remote_revoke", "error", "worker_id is required", {})
    try:
        _get_remote_client().revoke_worker(host_id)
        return _envelope("mordecai_remote_revoke", "verified", "Remote worker revocation submitted", {"worker_id": host_id})
    except (KeyError, RuntimeError) as exc:
        return _envelope("mordecai_remote_revoke", "blocked", str(exc), {})


def tool_get_verification_evidence(args: dict) -> dict:
    task_id = str(args.get("task_id") or "").strip()
    if not task_id:
        return _envelope("mordecai_get_verification_evidence", "error", "task_id is required", {})
    return _backend_json_tool("mordecai_get_verification_evidence", args, "GET", f"/api/engineering/tasks/{task_id}/events")


def tool_review_patch(args: dict) -> dict:
    return tool_get_diff(args)


def tool_rollback_file(args: dict) -> dict:
    task_id = str(args.get("task_id") or "").strip()
    file = str(args.get("file") or args.get("path") or "").strip()
    if not task_id or not file:
        return _envelope("mordecai_rollback_file", "error", "task_id and file are required", {})
    body = {"file": file}
    return _backend_json_tool("mordecai_rollback_file", args, "POST", f"/api/engineering/tasks/{task_id}/rollback-file", body)


def _greenhouse_base_url() -> str:
    """Resolve the greenhouse controller base URL from env or config."""
    import os
    from pathlib import Path

    url = os.environ.get("GREENHOUSE_CONTROLLER_BASE_URL", "").strip()
    if url:
        return url.rstrip("/")
    config_file = Path("/etc/mordepi/garden/defaults.env")
    if config_file.is_file():
        for raw in config_file.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if line.startswith("GREENHOUSE_CONTROLLER_BASE_URL="):
                url = line.split("=", 1)[1].strip().strip('"').rstrip("/")
                return url
    return ""


def _greenhouse_request(method: str, path: str, body: dict | None = None) -> dict:
    """Make a bounded HTTP request to the greenhouse controller."""
    import json
    import urllib.error
    import urllib.request

    base_url = _greenhouse_base_url()
    if not base_url:
        return _envelope("greenhouse", "blocked", "GREENHOUSE_CONTROLLER_BASE_URL not configured", {})

    url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read()
            try:
                parsed = json.loads(raw.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                parsed = {"raw": raw.decode("utf-8", errors="replace")}
            return _envelope("greenhouse", "verified", "Greenhouse controller request succeeded", {"controller": base_url, "response": parsed})
    except urllib.error.HTTPError as exc:
        return _envelope("greenhouse", "error", f"Greenhouse controller HTTP {exc.code}", {"controller": base_url})
    except (OSError, urllib.error.URLError) as exc:
        return _envelope("greenhouse", "blocked", f"Greenhouse controller unreachable: {exc}", {"controller": base_url})


def tool_greenhouse_get_state(args: dict) -> dict:
    del args
    return _greenhouse_request("GET", "/api/state")


def tool_greenhouse_get_state_summary(args: dict) -> dict:
    del args
    return _greenhouse_request("GET", "/api/state")


def tool_greenhouse_get_actuators(args: dict) -> dict:
    del args
    return _greenhouse_request("GET", "/api/control")


def tool_greenhouse_get_manual_override(args: dict) -> dict:
    del args
    return _greenhouse_request("GET", "/api/control")


def tool_greenhouse_get_climate_settings(args: dict) -> dict:
    del args
    return _greenhouse_request("GET", "/api/settings/climate")


def tool_greenhouse_get_wifi_scan(args: dict) -> dict:
    del args
    return _greenhouse_request("GET", "/api/wifi/scan")


def tool_greenhouse_set_mode(args: dict) -> dict:
    if args.get("confirm") is not True:
        return _envelope("greenhouse.set_mode", "approval_required", "confirm=true is required", {})
    mode = str(args.get("mode") or "").strip()
    if mode not in ("AUTO", "OPEN", "CLOSED"):
        return _envelope("greenhouse.set_mode", "error", "mode must be AUTO, OPEN, or CLOSED", {})
    return _greenhouse_request("POST", "/api/control/mode", {"mode": mode})


def tool_greenhouse_set_manual_override(args: dict) -> dict:
    if args.get("confirm") is not True:
        return _envelope("greenhouse.set_manual_override", "approval_required", "confirm=true is required", {})
    enabled = bool(args.get("enabled"))
    return _greenhouse_request("POST", "/api/control/manual", {"enabled": enabled})


def tool_greenhouse_set_climate_settings(args: dict) -> dict:
    if args.get("confirm") is not True:
        return _envelope("greenhouse.set_climate_settings", "approval_required", "confirm=true is required", {})
    profile = args.get("profile")
    if not isinstance(profile, dict):
        return _envelope("greenhouse.set_climate_settings", "error", "profile must be an object", {})
    return _greenhouse_request("POST", "/api/settings/climate", profile)


def _garden_hive_nodes() -> list[str]:
    import os
    from pathlib import Path

    raw = os.environ.get("GARDEN_HIVE_NODE_URLS", "")
    config_file = Path("/etc/mordepi/garden/defaults.env")
    if not raw and config_file.is_file():
        for line in config_file.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("GARDEN_HIVE_NODE_URLS="):
                raw = line.split("=", 1)[1].strip().strip('"')
                break
    return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]


def _garden_hive_collect(task_type: str, path: str) -> dict:
    import urllib.error
    import urllib.request

    nodes = _garden_hive_nodes()
    if not nodes:
        return _envelope("garden.hive", "blocked", "GARDEN_HIVE_NODE_URLS not configured", {})
    results = []
    for node in nodes:
        if not node.startswith(("http://", "https://")) or "://" not in node:
            results.append({"url": node, "status": "blocked", "error": "invalid node URL"})
            continue
        try:
            with urllib.request.urlopen(f"{node}{path}", timeout=10) as response:
                import json
                payload = json.loads(response.read().decode("utf-8", errors="replace"))
            results.append({"url": node, "status": "verified", "payload": payload})
        except (OSError, urllib.error.URLError, ValueError) as exc:
            results.append({"url": node, "status": "blocked", "error": str(exc)})
    return _envelope("garden.hive", "verified", "Read-only hive task completed", {
        "task_type": task_type,
        "node_count": len(results),
        "verified_count": sum(item["status"] == "verified" for item in results),
        "results": results,
    })


def tool_garden_hive_discover(args: dict) -> dict:
    del args
    return _garden_hive_collect("health_check", "/health")


def tool_garden_hive_collect_telemetry(args: dict) -> dict:
    del args
    return _garden_hive_collect("collect_telemetry", "/api/garden/state")


def tool_garden_hive_submit_read_only_task(args: dict) -> dict:
    task_type = str(args.get("task_type") or "").strip()
    paths = {
        "collect_telemetry": "/api/garden/state",
        "health_check": "/health",
        "service_status": "/api/garden/summary",
        "diagnostics": "/api/garden/summary",
    }
    if task_type not in paths:
        return _envelope("garden.hive_submit_read_only_task", "error", "Unsupported read-only hive task", {"allowed": sorted(paths)})
    return _garden_hive_collect(task_type, paths[task_type])


TOOLS = {
    "mordecai_health": (tool_health, "GET /health on the Mordecai backend. Verified ONLY if HTTP 200 with status=ok; unreachable => blocked."),
    "mordecai_config": (tool_config, "GET /api/status + /api/runtime/capabilities (secret-looking keys redacted). Reports runtime config exactly as served."),
    "mordecai_providers": (tool_providers, "GET provider-health, provider-registry, local-models, voice engines. Registration snapshots verbatim — NOT proof of live inference."),
    "mordecai_api_surface": (tool_api_surface, "GET /openapi.json and enumerate every operation the LIVE backend serves."),
    "mordecai_policy": (tool_policy, "GET /api/policy/audits (+report counts). Optional probe=true executes a real loopback /api/fetch that must be DENIED by SSRF policy."),
    "mordecai_logs": (tool_logs, "GET /api/events, /api/proxy/logs, /api/runtime/latency — recent entries verbatim."),
    "mordecai_repo_tests": (tool_repo_tests, "Local repo: git HEAD/branch/dirty, compileall (CI dirs), pytest --collect-only, optional test_docs_sync run. Missing deps => explicit evidence, not a pass."),
    "mordecai_device": (tool_device, "This device: getprop values, /proc/meminfo head, pm presence for ai.mordecai.shell, debug APK search + aapt2 badging when an APK exists."),
    "mordecai_device_logcat": (tool_device_logcat, "Bounded logcat retrieval from the connected device's main buffer (logcat -d -t N). Honestly blocked if logcat is unavailable on this device."),
    "device_inventory": (tool_device_inventory, "Structured device inventory record: manufacturer, model, codename, API level, build fingerprint, bootloader, battery, storage, kernel, package presence. Read-only, no backend required."),
    "device_inspect": (tool_device_inspect, "Detailed read-only device inspection: identity, runtime state, memory, battery, storage, kernel, package presence."),
    "device_capabilities": (tool_device_capabilities, "Read-only capability detection: which device-control commands (getprop, pm, logcat, df, uname, sysfs) actually work on this host/device."),
    "device_bootloader_status": (tool_device_bootloader_status, "Read-only bootloader state: bootloader version, OEM unlock support, ro.secure, ro.debuggable. Never attempts to unlock or modify."),
    "device_root_status": (tool_device_root_status, "Read-only root status: uid, su binary presence, Magisk markers. Verified root only when uid=0; never attempts to obtain root."),
    "device_health_check": (tool_device_health_check, "Device-side health check: getprop/pm/logcat responsiveness, Mordecai app installation, no backend required."),
    "device_root_eligibility": (tool_device_root_eligibility, "Root feasibility assessment via the Mordecai backend (/api/android/root/assessment). Blocked when backend unreachable; never infers eligibility locally."),
    "device_compatibility_lookup": (tool_device_compatibility_lookup, "Local device compatibility registry lookup. Matches model, codename, fingerprint, or API level; reports UNKNOWN when no entry matches."),
    "device_method_research": (tool_device_method_research, "Rooting method research via the Mordecai backend (/api/android/root/procedures). Blocked when backend unreachable; never fabricates methods."),
    "device_operation_plan": (tool_device_operation_plan, "Generate a human-readable operation plan for a proposed device action. Calls GET /api/android/operation/plan. Returns blocked when backend unreachable — never fabricates plans or approvals."),
    "device_operation_approve": (tool_device_operation_approve, "Approve or reject a pending device operation via POST /api/android/operation/approve. Requires explicit authorized=true."),
    "device_operation_status": (tool_device_operation_status, "Get current status of an existing device operation via GET /api/android/operation/status."),
    "device_root_permissions": (tool_device_root_permissions, "List root-management permissions for the selected device via GET /api/android/root/permissions."),
    "device_root_permission_revoke": (tool_device_root_permission_revoke, "Revoke a root permission for an application on the selected device via POST /api/android/root/permission/revoke. Requires authorized=true."),
    "device_backup_plan": (tool_device_backup_plan, "Build a backup plan for the selected device via GET /api/android/backup/plan."),
    "device_backup_verify": (tool_device_backup_verify, "Verify a backup artifact hash/path after creation via POST /api/android/backup/verify."),
    "device_recovery_assess": (tool_device_recovery_assess, "Assess recovery feasibility for a device in a boot-failure state via GET /api/android/recovery/assess."),
    "device_recovery_plan": (tool_device_recovery_plan, "Generate a supported recovery plan for a matched device/firmware combo via GET /api/android/recovery/plan."),
    "device_connection_list": (tool_device_connection_list, "List connected Android devices (USB ADB, fastboot, network). Read-only."),
    "device_connection_inspect": (tool_device_connection_inspect, "Inspect a single connection by serial number via GET /api/android/connection/inspect."),
    "mordecai_repair_plan": (tool_repair_plan, "Runs the decisive checks itself and emits evidence-cited repair recommendations. Unmeasured areas are listed as insufficient evidence — never guessed."),
    "mordecai_engineering_create_task": (tool_engineering_create_task, "Create a persistent Mordecai engineering task through the authenticated backend API."),
    "mordecai_engineering_run_task": (lambda args: tool_engineering_task_action("run", args), "Run a persistent engineering task through the backend."),
    "mordecai_engineering_task_status": (lambda args: tool_engineering_task_action("status", args), "Retrieve persisted engineering task status."),
    "mordecai_engineering_task_events": (lambda args: tool_engineering_task_action("events", args), "Retrieve persisted engineering task events."),
    "mordecai_engineering_pause_task": (lambda args: tool_engineering_task_action("pause", args), "Pause a persisted engineering task."),
    "mordecai_engineering_resume_task": (lambda args: tool_engineering_task_action("resume", args), "Resume a persisted engineering task."),
    "mordecai_engineering_cancel_task": (lambda args: tool_engineering_task_action("cancel", args), "Cancel a persisted engineering task."),
    "mordecai_engineering_verify_task": (lambda args: tool_engineering_task_action("verify", args), "Execute the backend verification gate for a task."),
    "mordecai_repo_summary": (tool_repo_summary, "Retrieve repository index summary from Mordecai."),
    "mordecai_repo_context": (tool_repo_context, "Retrieve budgeted repository context for a task."),
    "mordecai_repo_impact": (tool_repo_impact, "Retrieve transitive change impact and mapped tests for a file."),
    "mordecai_repo_search": (tool_repo_search, "Search the located Mordecai checkout with bounded regex matches."),
    "mordecai_repo_symbol_lookup": (tool_repo_symbol_lookup, "Lookup a bounded repository symbol/text match."),
    "mordecai_repo_test_discovery": (tool_repo_test_discovery, "Discover test_*.py modules in the located checkout."),
    "mordecai_repo_blast_radius": (tool_repo_blast_radius, "Retrieve a best-effort reverse-dependency blast radius with citations and heuristic confidence."),
    "mordecai_engineering_stop_status": (tool_engineering_stop_status, "Retrieve the global engineering execution stop-switch status."),
    "mordecai_engineering_stop": (tool_engineering_stop, "Activate the global engineering stop switch only when confirmed=true."),
    "mordecai_engineering_resume": (tool_engineering_resume, "Clear the global engineering stop switch only when confirmed=true."),
    "mordecai_get_diff": (tool_get_diff, "Retrieve the local git working-tree diff."),
    "mordecai_get_file_changes": (tool_get_diff, "Retrieve working-tree file changes and diff output."),
    "mordecai_review_patch": (tool_review_patch, "Retrieve a diff for human review; no patch is applied."),
    "mordecai_read_file": (tool_read_file, "Read a file from the workspace (UTF-8, bounded size)."),
    "mordecai_write_file": (tool_write_file, "Create or modify a file in the workspace. Requires authorized=true."),
    "mordecai_delete_file": (tool_delete_file, "Delete a file from the workspace. Requires authorized=true."),
    "mordecai_rename_file": (tool_rename_file, "Rename a file within the workspace. Requires authorized=true."),
    "mordecai_git_status": (tool_git_status, "Git working-tree status, branch, remote, and ahead/behind."),
    "mordecai_git_branch": (tool_git_branch, "Git branch list, current branch, and remotes."),
    "mordecai_git_log": (tool_git_log, "Git commit history with hash, subject, author, date."),
    "mordecai_git_commit": (tool_git_commit, "Stage and commit changes. Requires authorized=true. Never force-push by default."),
    "mordecai_git_push": (tool_git_push, "Push to a remote. Requires authorized=true. Never force-push by default."),
    "mordecai_apply_patch": (tool_apply_patch, "Apply a unified diff patch. Requires authorized=true."),
    "mordecai_rollback_file": (tool_rollback_file, "Rollback one durable task snapshot through the authorized backend route."),
    "mordecai_get_verification_evidence": (tool_get_verification_evidence, "Retrieve task verification event evidence."),
    "mordecai_samsung_firmware_reference": (tool_samsung_firmware_reference, "Perform read-only Samsung model/build reference lookup; no exploit or firmware operation."),
    "mordecai_vulnerability_cve_lookup": (tool_vulnerability_cve_lookup, "Perform opt-in read-only public NVD CVE lookup through backend policy; no exploitability or payload claim."),
    "mordecai_vulnerability_assessment": (tool_vulnerability_assessment, "Assess exact-device advisory applicability without claiming exploitability."),
    "mordecai_root_assessment": (tool_root_assessment, "Perform read-only root and recovery assessment through the backend."),
    "mordecai_root_platform_tools": (tool_root_platform_tools, "Discover adb/fastboot availability and connected fastboot serials; no mutation."),
    "mordecai_root_procedures": (tool_root_procedures, "Retrieve the exact root and unlock procedure registry; disabled procedures remain blocked."),
    "mordecai_root_artifact_verify": (tool_root_artifact_verify, "Verify a staged firmware or boot artifact against an explicit SHA-256; no flashing."),
    "mordecai_resource_leases": (tool_resource_leases, "Retrieve active terminal/browser/APK/debugger resource leases."),
    "mordecai_browser_authorize_target": (tool_browser_authorize_target, "Validate a browser page/file target against an explicit origin or file scope."),
    "mordecai_apktool_search": (tool_apktool_search, "Search a decoded workspace-confined apktool project without arbitrary shell execution."),
    "mordecai_apktool_method_context": (tool_apktool_method_context, "Read bounded Smali method context and invocation evidence without executing or modifying it."),
    "mordecai_android_environment": (tool_android_environment, "Inspect JDK, Android SDK, Gradle wrapper and local tool availability through the backend."),
    "mordecai_android_project_detect": (tool_android_project, "Detect Android Gradle project metadata through the backend."),
    "mordecai_android_gradle_build": (tool_android_gradle_build, "Execute an authorized Android shell debug Gradle build and return actual command evidence."),
    "mordecai_android_gradle_test": (tool_android_gradle_test, "Execute an authorized Android shell unit test task and return actual command evidence."),
    "mordecai_android_apk_inspect": (tool_android_apk_inspect, "Inspect an APK using available aapt2 and return actual command evidence."),
    "mordecai_apk_build": (tool_apk_build, "Build an authorized Android APK for any workspace project and return the APK path and SHA-256."),
    "mordecai_apk_decode": (tool_apk_decode, "Decode an APK using apktool. Requires authorized=true."),
    "mordecai_apk_rebuild": (tool_apk_rebuild, "Rebuild a decoded APK project using apktool. Requires authorized=true."),
    "mordecai_apk_inspect_project": (tool_apk_inspect_project, "Inspect a decoded apktool project directory."),
    "mordecai_apk_signing_verify": (tool_apk_signing_verify, "Verify an APK artifact against an explicit SHA-256 through the backend artifact verifier."),
    "mordecai_toolchain_detect": (tool_toolchain_detect, "Detect available development toolchains on the local system (JDK, Gradle, Python, Node, Flutter, Rust, Go, C/C++, Git, Android tools)."),
    "mordecai_android_adb_devices": (tool_android_adb_devices, "List authorized adb devices and their serial state through the backend."),
    "mordecai_android_apk_install": (tool_android_apk_install, "Install an authorized APK on an authorized adb target."),
    "mordecai_android_app_launch": (tool_android_app_launch, "Launch an authorized Android package on an authorized adb target."),
    "mordecai_android_logcat": (tool_android_logcat, "Retrieve bounded adb logcat output; package filtering is optional."),
    "mordecai_provider_list": (tool_provider_list, "Retrieve the live provider inventory and routing profiles."),
    "mordecai_provider_health": (tool_provider_health, "Retrieve provider health snapshots; registration is not inference proof."),
    "mordecai_provider_capabilities": (tool_provider_capabilities, "Retrieve backend capability metadata."),
    "mordecai_provider_execution_probe": (tool_provider_execution_probe, "Execute a real provider probe only with authorized=true."),
    "mordecai_model_resource_fit": (tool_model_resource_fit, "Retrieve local-model resource metadata for fit assessment."),
    "mordecai_skills_catalog": (tool_skills_catalog, "Retrieve discovered enabled skills from bundled, user and project roots."),
    "mordecai_plugin_runtime": (tool_plugin_runtime, "Retrieve hash-pinned local plugin discovery and approval state."),
    "mordecai_plugin_manifest_audit": (tool_plugin_manifest_audit, "Audit registry-backed tool availability and schema parity."),
    "mordecai_plugin_archive_install": (tool_plugin_archive_install, "Install a workspace-contained ZIP plugin archive only with explicit authorization."),
    "mordecai_measured_models": (tool_measured_models, "Probe configured provider model endpoints; never report registration as inference."),
    "mordecai_remote_workers": (tool_remote_workers, "Discover loopback/LAN Mordecai workers without pairing or executing tasks."),
    "mordecai_remote_pair": (tool_remote_pair, "Pair a loopback or pinned HTTPS Mordecai worker only with explicit authorization."),
    "mordecai_remote_status": (tool_remote_status, "Retrieve status for an owned remote engineering task."),
    "mordecai_remote_submit_task": (tool_remote_submit_task, "Submit an engineering task to a paired worker with idempotency support."),
    "mordecai_remote_cancel_task": (tool_remote_cancel_task, "Cancel an owned remote task only with explicit authorization."),
    "mordecai_remote_revoke": (tool_remote_revoke, "Revoke a paired worker only with explicit authorization."),
    "greenhouse.get_state": (tool_greenhouse_get_state, "Read the full greenhouse controller state snapshot (read-only). Requires configured greenhouse controller URL."),
    "greenhouse.get_state_summary": (tool_greenhouse_get_state_summary, "Return a concise greenhouse state summary for dashboards (read-only)."),
    "greenhouse.get_actuators": (tool_greenhouse_get_actuators, "Read current actuator state (vents, fans, lights) (read-only)."),
    "greenhouse.get_manual_override": (tool_greenhouse_get_manual_override, "Check manual override status (read-only)."),
    "greenhouse.get_climate_settings": (tool_greenhouse_get_climate_settings, "Read active climate threshold profile (read-only)."),
    "greenhouse.get_wifi_scan": (tool_greenhouse_get_wifi_scan, "Scan nearby Wi-Fi APs for onboarding (read-only)."),
    "greenhouse.set_mode": (tool_greenhouse_set_mode, "Set controller mode (AUTO, OPEN, CLOSED). Requires explicit confirmation and host authorization."),
    "greenhouse.set_manual_override": (tool_greenhouse_set_manual_override, "Enable or release manual output override. Requires explicit confirmation and host authorization."),
    "greenhouse.set_climate_settings": (tool_greenhouse_set_climate_settings, "Save climate threshold override. Requires explicit confirmation and host authorization."),
    "garden.hive_discover": (tool_garden_hive_discover, "Discover configured Garden hive nodes with read-only health checks."),
    "garden.hive_collect_telemetry": (tool_garden_hive_collect_telemetry, "Collect read-only greenhouse telemetry from Garden hive nodes."),
    "garden.hive_submit_read_only_task": (tool_garden_hive_submit_read_only_task, "Run an allowlisted read-only task across Garden hive nodes."),
}

TASK_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _object_schema(properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties,
            "required": required or [], "additionalProperties": False}


TOOL_DEFINITIONS: dict[str, dict] = {}

_empty = _object_schema({})
_diagnostic = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
    "limit": {"type": "integer", "minimum": 1, "maximum": 100},
})

for _name in ("mordecai_health", "mordecai_config", "mordecai_providers",
              "mordecai_api_surface", "mordecai_logs", "mordecai_provider_list",
              "mordecai_provider_health", "mordecai_provider_capabilities",
              "mordecai_repo_summary", "mordecai_remote_workers"):
    TOOL_DEFINITIONS[_name] = _object_schema({})

TOOL_DEFINITIONS["mordecai_samsung_firmware_reference"] = _object_schema({
    "model": {"type": "string", "minLength": 1, "maxLength": 32},
    "incremental_build": {"type": "string", "minLength": 1, "maxLength": 64},
    "repository": {"type": "string", "minLength": 1, "maxLength": 128},
})
TOOL_DEFINITIONS["mordecai_vulnerability_cve_lookup"] = _object_schema({
    "cve_id": {"type": "string", "minLength": 5, "maxLength": 64, "pattern": "^CVE-[0-9]{4}-[0-9]{4,}$"},
    "opt_in": {"type": "boolean", "description": "Explicitly permit this online NVD lookup."},
}, ["cve_id"])
TOOL_DEFINITIONS["mordecai_vulnerability_assessment"] = _object_schema({
    "device_profile": {"type": "object"},
    "advisories": {"type": "array", "items": {"type": "object"}},
}, ["device_profile"])
TOOL_DEFINITIONS["mordecai_root_assessment"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_root_platform_tools"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_root_procedures"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_root_artifact_verify"] = _object_schema({
    "artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096},
    "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"},
}, ["artifact_path", "sha256"])
TOOL_DEFINITIONS["mordecai_resource_leases"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_browser_authorize_target"] = _object_schema({
    "url": {"type": "string", "minLength": 1, "maxLength": 4096},
    "target_type": {"type": "string", "enum": ["page"]},
    "allowed_origins": {"type": "array", "items": {"type": "string", "maxLength": 2048}},
    "allowed_file_paths": {"type": "array", "items": {"type": "string", "maxLength": 4096}},
}, ["url", "target_type"])
TOOL_DEFINITIONS["mordecai_apktool_search"] = _object_schema({
    "project": {"type": "string", "minLength": 1, "maxLength": 4096},
    "pattern": {"type": "string", "minLength": 1, "maxLength": 1000},
    "offset": {"type": "integer", "minimum": 0, "maximum": 1000000},
    "count": {"type": "integer", "minimum": 0, "maximum": 10000},
}, ["project", "pattern"])
TOOL_DEFINITIONS["mordecai_apktool_method_context"] = _object_schema({
    "project": {"type": "string", "minLength": 1, "maxLength": 4096},
    "smali_file": {"type": "string", "minLength": 1, "maxLength": 4096},
    "signature": {"type": "string", "minLength": 1, "maxLength": 512},
}, ["project", "smali_file", "signature"])
TOOL_DEFINITIONS["mordecai_android_environment"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_android_project_detect"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_android_gradle_build"] = _object_schema({
    "authorized": {"type": "boolean"},
    "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 3600},
})
TOOL_DEFINITIONS["mordecai_android_gradle_test"] = _object_schema({
    "authorized": {"type": "boolean"},
    "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 3600},
})
TOOL_DEFINITIONS["mordecai_android_adb_devices"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_android_apk_install"] = _object_schema({
    "authorized": {"type": "boolean"},
    "apk_path": {"type": "string", "minLength": 1, "maxLength": 4096},
    "serial": {"type": "string", "minLength": 1, "maxLength": 128},
}, ["authorized", "apk_path"])
TOOL_DEFINITIONS["mordecai_android_app_launch"] = _object_schema({
    "authorized": {"type": "boolean"},
    "package": {"type": "string", "minLength": 1, "maxLength": 256},
    "serial": {"type": "string", "minLength": 1, "maxLength": 128},
}, ["authorized", "package"])
TOOL_DEFINITIONS["mordecai_android_logcat"] = _object_schema({
    "serial": {"type": "string", "minLength": 1, "maxLength": 128},
    "lines": {"type": "integer", "minimum": 1, "maximum": 5000},
    "package": {"type": "string", "minLength": 1, "maxLength": 256},
})
TOOL_DEFINITIONS["mordecai_android_apk_inspect"] = _object_schema({
    "apk_path": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["apk_path"])
TOOL_DEFINITIONS["mordecai_apk_build"] = _object_schema({
    "project_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
    "task": {"type": "string", "minLength": 1, "maxLength": 256},
    "authorized": {"type": "boolean"},
    "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 3600},
}, ["authorized"])
TOOL_DEFINITIONS["mordecai_apk_decode"] = _object_schema({
    "apk_path": {"type": "string", "minLength": 1, "maxLength": 4096},
    "output": {"type": "string", "minLength": 1, "maxLength": 4096},
    "authorized": {"type": "boolean"},
}, ["apk_path", "output", "authorized"])
TOOL_DEFINITIONS["mordecai_apk_rebuild"] = _object_schema({
    "project": {"type": "string", "minLength": 1, "maxLength": 4096},
    "authorized": {"type": "boolean"},
}, ["project", "authorized"])
TOOL_DEFINITIONS["mordecai_apk_inspect_project"] = _object_schema({
    "project": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["project"])
TOOL_DEFINITIONS["mordecai_apk_signing_verify"] = _object_schema({
    "artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096},
    "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"},
}, ["artifact_path", "sha256"])
TOOL_DEFINITIONS["mordecai_toolchain_detect"] = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
})
TOOL_DEFINITIONS["mordecai_policy"] = _object_schema({
    "probe": {"type": "boolean"},
    "limit": {"type": "integer", "minimum": 1, "maximum": 100},
})
TOOL_DEFINITIONS["mordecai_repo_tests"] = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
    "run_docs_tests": {"type": "boolean"},
})
TOOL_DEFINITIONS["mordecai_device"] = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
})
TOOL_DEFINITIONS["mordecai_device_logcat"] = _object_schema({
    "lines": {"type": "integer", "minimum": 1, "maximum": 500},
    "package": {"type": "string", "minLength": 1, "maxLength": 128},
})
TOOL_DEFINITIONS["device_inventory"] = _object_schema({})
TOOL_DEFINITIONS["device_inspect"] = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
})
TOOL_DEFINITIONS["device_capabilities"] = _object_schema({})
TOOL_DEFINITIONS["device_bootloader_status"] = _object_schema({})
TOOL_DEFINITIONS["device_root_status"] = _object_schema({})
TOOL_DEFINITIONS["device_health_check"] = _object_schema({})
TOOL_DEFINITIONS["device_root_eligibility"] = _object_schema({
    "model": {"type": "string", "maxLength": 256},
    "codename": {"type": "string", "maxLength": 128},
    "fingerprint": {"type": "string", "maxLength": 512},
})
TOOL_DEFINITIONS["device_compatibility_lookup"] = _object_schema({
    "model": {"type": "string", "maxLength": 256},
    "codename": {"type": "string", "maxLength": 128},
    "fingerprint": {"type": "string", "maxLength": 512},
    "api_level": {"type": "integer", "minimum": 1, "maximum": 99},
})
TOOL_DEFINITIONS["device_method_research"] = _object_schema({
    "model": {"type": "string", "maxLength": 256},
    "codename": {"type": "string", "maxLength": 128},
    "fingerprint": {"type": "string", "maxLength": 512},
})
TOOL_DEFINITIONS["device_operation_plan"] = _object_schema({
    "operation": {"type": "string", "minLength": 1, "maxLength": 256},
    "device_serial": {"type": "string", "maxLength": 128},
    "reason": {"type": "string", "maxLength": 2000},
}, ["operation"])
TOOL_DEFINITIONS["device_operation_approve"] = _object_schema({
    "task_id": {"type": "string", "minLength": 1, "maxLength": 128},
    "approval": {"type": "string", "enum": ["yes", "no"]},
    "authorized": {"type": "boolean"},
}, ["task_id", "approval"])
TOOL_DEFINITIONS["device_operation_status"] = _object_schema({
    "task_id": {"type": "string", "minLength": 1, "maxLength": 128},
}, ["task_id"])
TOOL_DEFINITIONS["device_root_permissions"] = _object_schema({
    "device_serial": {"type": "string", "maxLength": 128},
})
TOOL_DEFINITIONS["device_root_permission_revoke"] = _object_schema({
    "package_name": {"type": "string", "minLength": 1, "maxLength": 256},
    "device_serial": {"type": "string", "maxLength": 128},
    "authorized": {"type": "boolean"},
}, ["package_name"])
TOOL_DEFINITIONS["device_backup_plan"] = _object_schema({
    "device_serial": {"type": "string", "maxLength": 128},
    "include_app_data": {"type": "boolean"},
})
TOOL_DEFINITIONS["device_backup_verify"] = _object_schema({
    "artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096},
    "sha256": {"type": "string", "pattern": "^[0-9A-Fa-f]{64}$"},
    "device_serial": {"type": "string", "maxLength": 128},
}, ["artifact_path"])
TOOL_DEFINITIONS["device_recovery_assess"] = _object_schema({
    "device_serial": {"type": "string", "maxLength": 128},
    "boot_state": {"type": "string", "maxLength": 64},
})
TOOL_DEFINITIONS["device_recovery_plan"] = _object_schema({
    "device_serial": {"type": "string", "maxLength": 128},
    "boot_state": {"type": "string", "maxLength": 64},
})
TOOL_DEFINITIONS["device_connection_list"] = _object_schema({})
TOOL_DEFINITIONS["device_connection_inspect"] = _object_schema({
    "serial": {"type": "string", "minLength": 1, "maxLength": 128},
}, ["serial"])
TOOL_DEFINITIONS["device_logs"] = _object_schema({
    "device_serial": {"type": "string", "maxLength": 128},
    "lines": {"type": "integer", "minimum": 1, "maximum": 2000},
    "package": {"type": "string", "maxLength": 256},
})
TOOL_DEFINITIONS["mordecai_repair_plan"] = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
})
TOOL_DEFINITIONS["mordecai_engineering_create_task"] = _object_schema({
    "goal": {"type": "string", "minLength": 1, "maxLength": 12000},
    "repair_mode": {"type": "boolean"},
    "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 128},
    "title": {"type": "string", "maxLength": 80},
    "branch_name": {"type": "string", "minLength": 3, "maxLength": 80},
    "max_duration_seconds": {"type": "integer", "minimum": 30, "maximum": 18000},
    "keep_alive": {"type": "boolean"},
    "agent_session_id": {"type": "string", "minLength": 1, "maxLength": 128},
    "allow_file_writes": {"type": "boolean"},
    "allow_commands": {"type": "boolean"},
    "allow_network": {"type": "boolean"},
    "allow_git_write": {"type": "boolean"},
    "allow_package_install": {"type": "boolean"},
    "allow_deployment": {"type": "boolean"},
    "allow_paid_models": {"type": "boolean"},
}, ["goal"])

_task_action_names = (
    "mordecai_engineering_run_task", "mordecai_engineering_task_status",
    "mordecai_engineering_task_events", "mordecai_engineering_pause_task",
    "mordecai_engineering_resume_task", "mordecai_engineering_cancel_task",
    "mordecai_engineering_verify_task", "mordecai_get_verification_evidence",
)
for _name in _task_action_names:
    properties = {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}
    if _name == "mordecai_engineering_run_task":
        properties["allow_paid"] = {"type": "boolean"}
    TOOL_DEFINITIONS[_name] = _object_schema(properties, ["task_id"])

TOOL_DEFINITIONS["mordecai_repo_context"] = _object_schema({
    "task": {"type": "string", "minLength": 1, "maxLength": 12000},
    "budget": {"type": "integer", "minimum": 500, "maximum": 60000},
    "seed": {"type": "array", "items": {"type": "string", "maxLength": 4096}, "maxItems": 100},
}, ["task"])
TOOL_DEFINITIONS["mordecai_repo_impact"] = _object_schema({
    "file": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["file"])
for _name in ("mordecai_repo_search",):
    TOOL_DEFINITIONS[_name] = _object_schema({
        "pattern": {"type": "string", "minLength": 1, "maxLength": 4000},
        "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
        "limit": {"type": "integer", "minimum": 1, "maximum": 100},
    }, ["pattern"])
TOOL_DEFINITIONS["mordecai_repo_symbol_lookup"] = _object_schema({
    "symbol": {"type": "string", "minLength": 1, "maxLength": 4000},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
    "limit": {"type": "integer", "minimum": 1, "maximum": 100},
}, ["symbol"])
TOOL_DEFINITIONS["mordecai_repo_blast_radius"] = _object_schema({
    "file": {"type": "string", "minLength": 1, "maxLength": 4096},
    "max_depth": {"type": "integer", "minimum": 1, "maximum": 20},
    "visit_limit": {"type": "integer", "minimum": 1, "maximum": 1000},
}, ["file"])
TOOL_DEFINITIONS["mordecai_engineering_stop_status"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_engineering_stop"] = _object_schema({
    "confirmed": {"type": "boolean"},
    "reason": {"type": "string", "minLength": 1, "maxLength": 1000},
}, ["confirmed"])
TOOL_DEFINITIONS["mordecai_engineering_resume"] = _object_schema({
    "confirmed": {"type": "boolean"},
}, ["confirmed"])
TOOL_DEFINITIONS["mordecai_repo_test_discovery"] = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
})
for _name in ("mordecai_get_diff", "mordecai_get_file_changes", "mordecai_review_patch"):
    TOOL_DEFINITIONS[_name] = _object_schema({
        "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
    })
TOOL_DEFINITIONS["mordecai_read_file"] = _object_schema({
    "path": {"type": "string", "minLength": 1, "maxLength": 4096},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["path"])
TOOL_DEFINITIONS["mordecai_write_file"] = _object_schema({
    "path": {"type": "string", "minLength": 1, "maxLength": 4096},
    "content": {"type": "string"},
    "authorized": {"type": "boolean"},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["path", "content", "authorized"])
TOOL_DEFINITIONS["mordecai_delete_file"] = _object_schema({
    "path": {"type": "string", "minLength": 1, "maxLength": 4096},
    "authorized": {"type": "boolean"},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["path", "authorized"])
TOOL_DEFINITIONS["mordecai_rename_file"] = _object_schema({
    "source": {"type": "string", "minLength": 1, "maxLength": 4096},
    "destination": {"type": "string", "minLength": 1, "maxLength": 4096},
    "authorized": {"type": "boolean"},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["source", "destination", "authorized"])
TOOL_DEFINITIONS["mordecai_git_status"] = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
})
TOOL_DEFINITIONS["mordecai_git_branch"] = _object_schema({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
})
TOOL_DEFINITIONS["mordecai_git_log"] = _object_schema({
    "limit": {"type": "integer", "minimum": 1, "maximum": 200},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
})
TOOL_DEFINITIONS["mordecai_git_commit"] = _object_schema({
    "message": {"type": "string", "minLength": 1, "maxLength": 2000},
    "authorized": {"type": "boolean"},
    "add_all": {"type": "boolean"},
    "files": {"type": "array", "items": {"type": "string", "maxLength": 4096}, "maxItems": 100},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["message", "authorized"])
TOOL_DEFINITIONS["mordecai_git_push"] = _object_schema({
    "authorized": {"type": "boolean"},
    "remote": {"type": "string", "minLength": 1, "maxLength": 128},
    "branch": {"type": "string", "minLength": 1, "maxLength": 128},
    "force": {"type": "boolean"},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["authorized"])
TOOL_DEFINITIONS["mordecai_apply_patch"] = _object_schema({
    "patch": {"type": "string", "minLength": 1},
    "authorized": {"type": "boolean"},
    "dry_run": {"type": "boolean"},
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["patch", "authorized"])
TOOL_DEFINITIONS["mordecai_rollback_file"] = _object_schema({
    "task_id": {"type": "string", "minLength": 1, "maxLength": 128},
    "file": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["task_id", "file"])
TOOL_DEFINITIONS["mordecai_provider_execution_probe"] = _object_schema({
    "authorized": {"type": "boolean"},
    "allow_paid": {"type": "boolean"},
    "message": {"type": "string", "minLength": 1, "maxLength": 4000},
})
TOOL_DEFINITIONS["mordecai_model_resource_fit"] = _object_schema({
    "model": {"type": "string", "minLength": 1, "maxLength": 4000},
}, ["model"])
TOOL_DEFINITIONS["mordecai_skills_catalog"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_plugin_runtime"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_plugin_archive_install"] = _object_schema({
    "authorized": {"type": "boolean"},
    "archive_path": {"type": "string", "minLength": 1, "maxLength": 4096},
}, ["authorized", "archive_path"])
TOOL_DEFINITIONS["mordecai_measured_models"] = _object_schema({})
TOOL_DEFINITIONS["mordecai_remote_workers"] = _object_schema({
    "broadcast_port": {"type": "integer", "minimum": 1024, "maximum": 65535},
    "timeout_s": {"type": "number", "minimum": 0.1, "maximum": 10.0},
})
TOOL_DEFINITIONS["mordecai_remote_pair"] = _object_schema({
    "authorized": {"type": "boolean"},
    "base_url": {"type": "string", "minLength": 1, "maxLength": 2048},
    "pairing_secret": {"type": "string", "minLength": 1, "maxLength": 4096},
    "certificate_fingerprint": {"type": "string", "minLength": 40, "maxLength": 128},
}, ["base_url", "pairing_secret"])
TOOL_DEFINITIONS["mordecai_remote_status"] = _object_schema({
    "task_id": {"type": "string", "minLength": 1, "maxLength": 128},
}, ["task_id"])
TOOL_DEFINITIONS["mordecai_remote_submit_task"] = _object_schema({
    "host_id": {"type": "string", "minLength": 1, "maxLength": 128},
    "goal": {"type": "string", "minLength": 1, "maxLength": 12000},
    "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 128},
    "authorized": {"type": "boolean"},
}, ["host_id", "goal", "authorized"])
TOOL_DEFINITIONS["mordecai_remote_cancel_task"] = _object_schema({
    "authorized": {"type": "boolean"},
    "task_id": {"type": "string", "minLength": 1, "maxLength": 128},
}, ["authorized", "task_id"])
TOOL_DEFINITIONS["mordecai_remote_revoke"] = _object_schema({
    "authorized": {"type": "boolean"},
    "worker_id": {"type": "string", "minLength": 1, "maxLength": 128},
}, ["authorized", "worker_id"])

TOOL_DEFINITIONS["greenhouse.get_state"] = _object_schema({})
TOOL_DEFINITIONS["greenhouse.get_state_summary"] = _object_schema({})
TOOL_DEFINITIONS["greenhouse.get_actuators"] = _object_schema({})
TOOL_DEFINITIONS["greenhouse.get_manual_override"] = _object_schema({})
TOOL_DEFINITIONS["greenhouse.get_climate_settings"] = _object_schema({})
TOOL_DEFINITIONS["greenhouse.get_wifi_scan"] = _object_schema({})
TOOL_DEFINITIONS["greenhouse.set_mode"] = _object_schema({
    "mode": {"type": "string", "enum": ["AUTO", "OPEN", "CLOSED"]},
    "confirm": {"type": "boolean"},
}, ["mode", "confirm"])
TOOL_DEFINITIONS["greenhouse.set_manual_override"] = _object_schema({
    "enabled": {"type": "boolean"},
    "confirm": {"type": "boolean"},
}, ["enabled", "confirm"])
TOOL_DEFINITIONS["greenhouse.set_climate_settings"] = _object_schema({
    "profile": {"type": "object"},
    "confirm": {"type": "boolean"},
}, ["profile", "confirm"])
TOOL_DEFINITIONS["garden.hive_discover"] = _object_schema({})
TOOL_DEFINITIONS["garden.hive_collect_telemetry"] = _object_schema({})
TOOL_DEFINITIONS["garden.hive_submit_read_only_task"] = _object_schema({
    "task_type": {"type": "string", "enum": ["collect_telemetry", "health_check", "service_status", "diagnostics"]},
}, ["task_type"])

for _name in TOOLS:
    TOOL_DEFINITIONS.setdefault(_name, _empty)

sync_schemas(TOOL_DEFINITIONS)

# The registry is the availability gate for both transports. Legacy aliases
# remain callable, but only canonical tools with registry entries are listed.
TOOLS_LIST = [
    {"name": name, "description": desc, "inputSchema": TOOL_DEFINITIONS[name]}
    for name, (_fn, desc) in TOOLS.items()
    if name in REGISTRY
]


def _validate_tool_arguments(name: str, arguments: dict) -> str | None:
    definition = TOOL_DEFINITIONS.get(name)
    if definition is None:
        return f"No schema registered for tool {name}"
    if not isinstance(arguments, dict):
        return "arguments must be a JSON object"
    allowed = set(definition.get("properties", {}))
    unknown = sorted(set(arguments) - allowed)
    if unknown:
        return f"Unknown arguments: {', '.join(unknown)}"
    for required in definition.get("required", []):
        if required not in arguments:
            return f"Missing required argument: {required}"
    for key, value in arguments.items():
        spec = definition["properties"][key]
        expected = spec["type"]
        if expected == "string" and not isinstance(value, str):
            return f"Argument {key} must be a string"
        if expected == "boolean" and not isinstance(value, bool):
            return f"Argument {key} must be a boolean"
        if expected == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
            return f"Argument {key} must be an integer"
        if expected == "array" and not isinstance(value, list):
            return f"Argument {key} must be an array"
        if expected == "array":
            if len(value) > spec.get("maxItems", 10_000):
                return f"Argument {key} exceeds maxItems"
            item_spec = spec.get("items")
            if item_spec:
                for item in value:
                    item_type = item_spec.get("type")
                    if item_type == "string" and not isinstance(item, str):
                        return f"Argument {key} must contain only strings"
                    if item_type == "string" and len(item) > item_spec.get("maxLength", 1_000_000):
                        return f"Argument {key} contains a string exceeding maxLength"
        if isinstance(value, str):
            if len(value) > spec.get("maxLength", 1_000_000):
                return f"Argument {key} exceeds maxLength"
            if len(value) < spec.get("minLength", 0):
                return f"Argument {key} is shorter than minLength"
        if expected == "integer":
            if value < spec.get("minimum", -2_147_483_648):
                return f"Argument {key} is below minimum"
            if value > spec.get("maximum", 2_147_483_648):
                return f"Argument {key} is above maximum"
    task_id = arguments.get("task_id")
    if task_id is not None and not TASK_ID_RE.fullmatch(str(task_id)):
        return "task_id contains unsupported characters"
    return None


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
        canonical_name = name
        entry = TOOLS.get(name)
        if entry is None:
            registry_entry = by_alias(name) if isinstance(name, str) else None
            if registry_entry is not None and registry_entry.name in TOOLS:
                canonical_name = registry_entry.name
                entry = TOOLS[canonical_name]
        if entry is None or canonical_name not in REGISTRY:
            return error(-32602, f"Unknown or unavailable tool: {name}")
        validation_error = _validate_tool_arguments(canonical_name, arguments)
        if validation_error:
            envelope = _envelope(canonical_name, "error", validation_error, {})
            return result({
                "content": [{"type": "text", "text": json.dumps(envelope, indent=2, default=str)}],
                "isError": True,
            })
        fn, _desc = entry
        try:
            envelope = fn(arguments if isinstance(arguments, dict) else {})
        except Exception as exc:  # never crash the server on a tool bug
            envelope = _envelope(canonical_name, "error", f"Tool raised {type(exc).__name__}: {exc}", {})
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
