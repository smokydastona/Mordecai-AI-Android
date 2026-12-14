from __future__ import annotations

import hashlib
import json
import os
import subprocess
import threading
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class PluginManifest:
    name: str
    version: str
    description: str
    root: Path
    instructions: tuple[str, ...]
    skills: tuple[str, ...]
    mcp: dict[str, dict[str, Any]]


class WorkspaceTrust:
    """Hash-pinned approval for plugin roots; changed content requires reapproval."""

    def __init__(self, state_path: Path):
        self.state_path = state_path.resolve()
        self.state_path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict[str, str]:
        if not self.state_path.exists():
            return {}
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
            return payload if isinstance(payload, dict) else {}
        except (json.JSONDecodeError, OSError):
            return {}

    def _save(self, payload: dict[str, str]) -> None:
        temporary = self.state_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.state_path)

    def hash_root(self, root: Path) -> str:
        root = root.resolve()
        digest = hashlib.sha256()
        for path in sorted(root.rglob("*"), key=lambda item: item.as_posix().lower()):
            if not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            if relative.startswith(".git/") or "/.git/" in "/" + relative:
                continue
            digest.update(relative.encode("utf-8", "surrogatepass"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
        return digest.hexdigest()

    def approve(self, root: Path) -> bool:
        root = root.resolve()
        manifest = root / "plugin.json"
        if not manifest.is_file():
            return False
        payload = self._load()
        payload[str(root)] = self.hash_root(root)
        self._save(payload)
        return True

    def is_approved(self, root: Path) -> bool:
        root = root.resolve()
        payload = self._load()
        approved = payload.get(str(root))
        return bool(approved and approved == self.hash_root(root))


class PluginRuntime:
    """Discover and activate hash-approved local plugins; no network install/update."""

    def __init__(self, roots: Iterable[Path], trust: WorkspaceTrust | None = None) -> None:
        self.roots = [Path(root).resolve() for root in roots]
        self.trust = trust

    def discover(self) -> list[dict[str, object]]:
        discovered: list[dict[str, object]] = []
        seen: set[str] = set()
        for roots in self.roots:
            candidates = [roots / "plugin.json"] if (roots / "plugin.json").is_file() else list(roots.glob("*/plugin.json"))
            for manifest_path in candidates:
                manifest = self._parse(manifest_path)
                if manifest is None or manifest.name in seen:
                    continue
                seen.add(manifest.name)
                discovered.append({
                    "name": manifest.name,
                    "version": manifest.version,
                    "description": manifest.description,
                    "root": str(manifest.root),
                    "mcp_servers": sorted(manifest.mcp.keys()),
                })
        return sorted(discovered, key=lambda item: str(item["name"]))

    def _parse(self, manifest_path: Path) -> PluginManifest | None:
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        if not isinstance(payload, dict):
            return None
        name = str(payload.get("name") or "").strip()
        version = str(payload.get("version") or "").strip()
        description = str(payload.get("description") or "").strip()
        mcp = payload.get("mcp")
        if not name or not version or not description or not isinstance(mcp, dict):
            return None
        instructions = tuple(str(item) for item in payload.get("instructions") or [] if isinstance(item, str))
        skills = tuple(str(item) for item in payload.get("skills") or [] if isinstance(item, str))
        root = manifest_path.parent.resolve()
        safe_mcp: dict[str, dict[str, Any]] = {}
        for server_name, config in mcp.items():
            if isinstance(server_name, str) and server_name and isinstance(config, dict):
                safe_mcp[server_name] = config
        return PluginManifest(name, version, description, root, instructions, skills, safe_mcp)

    def install_archive(self, archive: Path, approved: bool = False) -> dict[str, object]:
        if not approved:
            return {"status": "approval_required", "detail": "Explicit plugin archive approval is required"}
        archive = archive.resolve()
        if not archive.is_file():
            return {"status": "blocked", "detail": "Plugin archive is missing"}
        destination_parent = self.roots[0] if self.roots else Path.cwd()
        destination_parent = destination_parent.resolve()
        destination_parent.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(archive) as bundle:
                infos = bundle.infolist()
                if not infos:
                    return {"status": "blocked", "detail": "Plugin archive is empty"}
                root_names = {Path(info.filename.replace("\\", "/")).parts[0] for info in infos if info.filename}
                if len(root_names) != 1:
                    return {"status": "blocked", "detail": "Plugin archive must contain one top-level directory"}
                root_name = next(iter(root_names))
                if root_name in {"", ".", ".."}:
                    return {"status": "blocked", "detail": "Unsafe plugin archive root"}
                for info in infos:
                    relative = Path(info.filename.replace("\\", "/"))
                    if relative.is_absolute() or ".." in relative.parts:
                        return {"status": "blocked", "detail": "Plugin archive contains path traversal"}
                    candidate = (destination_parent / relative).resolve()
                    if candidate != destination_parent and destination_parent not in candidate.parents:
                        return {"status": "blocked", "detail": "Plugin archive escapes installation root"}
                destination = destination_parent / root_name
                if destination.exists():
                    return {"status": "blocked", "detail": "Plugin destination already exists"}
                destination.mkdir(parents=True, exist_ok=False)
                bundle.extractall(destination_parent)
        except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
            return {"status": "blocked", "detail": f"Plugin archive rejected: {exc}"}
        manifest = destination / "plugin.json"
        if not manifest.is_file():
            return {"status": "blocked", "detail": "Plugin archive does not contain plugin.json"}
        parsed = self._parse(manifest)
        if parsed is None:
            return {"status": "blocked", "detail": "Plugin manifest is invalid"}
        if self.trust is not None:
            self.trust.approve(destination)
        return {"status": "installed_pending_activation", "name": parsed.name, "root": str(destination)}

    def resolve_mcp_command(self, manifest: PluginManifest, server_name: str) -> tuple[list[str], Path] | None:
        if self.trust is not None and not self.trust.is_approved(manifest.root):
            return None
        config = manifest.mcp.get(server_name)
        if not isinstance(config, dict) or config.get("type") != "stdio":
            return None
        command = config.get("command")
        if not isinstance(command, list) or not command or not all(isinstance(item, str) for item in command):
            return None
        resolved = [item.replace("{plugin:root}", str(manifest.root)) for item in command]
        for index, item in enumerate(resolved):
            if "\n" in item or "\r" in item or "\x00" in item:
                return None
            if item.startswith(str(manifest.root)):
                resolved[index] = str(Path(item).resolve())
        return resolved, manifest.root

    def activate(self, name: str) -> PluginManifest | None:
        for roots in self.roots:
            candidates = [roots / "plugin.json"] if (roots / "plugin.json").is_file() else list(roots.glob("*/plugin.json"))
            for manifest_path in candidates:
                manifest = self._parse(manifest_path)
                if manifest is None or manifest.name != name:
                    continue
                if self.trust is None or not self.trust.is_approved(manifest.root):
                    return None
                return manifest
        return None


class McpStdioConnection:
    """Launch an approved MCP stdio server and use bounded JSON-RPC framing."""

    def __init__(self, command: list[str], *, cwd: Path, timeout_seconds: float = 10.0):
        if not command:
            raise ValueError("MCP command is required")
        self.command = list(command)
        self.cwd = cwd.resolve()
        self.timeout_seconds = timeout_seconds
        self._lock = threading.RLock()
        self.process: subprocess.Popen[str] | None = None

    def start(self) -> None:
        if self.process is not None:
            return
        if not self.cwd.is_dir():
            raise RuntimeError("MCP working directory is unavailable")
        self.process = subprocess.Popen(
            self.command,
            cwd=str(self.cwd),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._lock:
            self.start()
            if self.process is None or self.process.stdin is None or self.process.stdout is None:
                raise RuntimeError("MCP transport unavailable")
            payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
            self.process.stdin.write(json.dumps(payload, sort_keys=True) + "\n")
            self.process.stdin.flush()
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError("MCP server returned no response")
            try:
                response = json.loads(line)
            except json.JSONDecodeError as exc:
                raise RuntimeError("MCP server returned invalid JSON") from exc
            if not isinstance(response, dict):
                raise RuntimeError("MCP response is not an object")
            if "error" in response:
                raise RuntimeError(str(response["error"]))
            result = response.get("result")
            return result if isinstance(result, dict) else {"result": result}

    def close(self) -> None:
        if self.process is not None:
            self.process.terminate()
            try:
                self.process.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self.process = None


class McpHttpConnection:
    def __init__(self, url: str, timeout_seconds: float = 10.0):
        if not url.startswith("http://127.0.0.1") and not url.startswith("https://"):
            raise ValueError("MCP HTTP endpoint must be loopback HTTP or HTTPS")
        self.url = url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode("utf-8")
        request = urllib.request.Request(self.url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            raw = response.read(10_000_000)
        parsed = json.loads(raw.decode("utf-8", "replace"))
        if not isinstance(parsed, dict):
            raise RuntimeError("MCP HTTP response is not an object")
        if "error" in parsed:
            raise RuntimeError(str(parsed["error"]))
        result = parsed.get("result")
        return result if isinstance(result, dict) else {"result": result}
