from __future__ import annotations

import base64
import json
import os
import platform
import shutil
import subprocess
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class RuntimeLifecycleState(BaseModel):
    mode: Literal["standard", "full"] = "standard"
    status: Literal["not_installed", "installing", "starting", "healthy", "degraded", "failed"] = "not_installed"
    version: str | None = None
    architecture: str
    detail: str = ""
    active_tasks: int = 0
    updated_at: str


class RuntimeLifecycle:
    def __init__(self, state_dir: Path, workspace_dir: Path):
        self.state_dir = state_dir
        self.workspace_dir = workspace_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "runtime-lifecycle.json"
        self._lock = threading.RLock()

    def architecture(self) -> str:
        machine = platform.machine().lower()
        if machine in {"x86_64", "amd64"}: return "x86_64"
        if machine in {"aarch64", "arm64"}: return "arm64-v8a"
        if machine.startswith("armv7") or machine.startswith("arm") : return "armeabi-v7a"
        return machine or "unknown"

    def load(self) -> RuntimeLifecycleState:
        with self._lock:
            if self.state_path.exists():
                try:
                    return RuntimeLifecycleState.model_validate_json(self.state_path.read_text(encoding="utf-8"))
                except Exception:
                    return self._default()
            return self._default()

    def _default(self) -> RuntimeLifecycleState:
        return RuntimeLifecycleState(
            mode="standard",
            status="not_installed",
            architecture=self.architecture(),
            detail="Standard execution is available; no full Mordecai runtime is installed",
            updated_at=datetime.now(UTC).isoformat(),
        )

    def save(self, state: RuntimeLifecycleState) -> RuntimeLifecycleState:
        with self._lock:
            temp = self.state_path.with_suffix(".tmp")
            temp.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
            temp.replace(self.state_path)
            return state

    def manifest(self) -> dict:
        state = self.load()
        return {
            "schema": "mordecai-runtime/v1",
            "version": state.version or "0.1.0",
            "minimumAppVersion": 1,
            "platform": "android",
            "architectures": ["arm64-v8a", "armeabi-v7a", "x86_64"],
            "components": ["mordecai-backend", "python-dependencies"],
            "assets": [],
            "sha256": {},
            "entrypoint": "runtime/start",
            "acceptanceStatus": "BLOCKED",
            "issue": "No verified Android-compatible packaged backend or asset is currently configured",
        }

    def install(self, version: str, architecture: str, install_models: bool, approved: bool) -> dict:
        install_id = uuid.uuid4().hex
        state = self.load()
        if not approved:
            state = state.model_copy(update={"status": "failed", "detail": "Full runtime installation requires approved=true", "updated_at": datetime.now(UTC).isoformat()})
            self.save(state)
            return {"install_id": install_id, "status": "blocked", "detail": state.detail}
        supported = {"arm64-v8a", "armeabi-v7a", "x86_64"}
        if architecture not in supported:
            detail = f"Unsupported architecture: {architecture}"
            state = state.model_copy(update={"status": "failed", "detail": detail, "updated_at": datetime.now(UTC).isoformat()})
            self.save(state)
            return {"install_id": install_id, "status": "failed", "detail": detail}
        detail = "No verified Android runtime asset or embedded CPython/Chaquopy package is configured"
        state = state.model_copy(update={"mode": "full", "status": "failed", "detail": detail, "updated_at": datetime.now(UTC).isoformat()})
        self.save(state)
        return {"install_id": install_id, "status": "blocked", "detail": detail}

    def start(self) -> RuntimeLifecycleState:
        state = self.load()
        if state.status == "healthy":
            return state
        detail = "Full Mordecai runtime is not installed"
        return self.save(state.model_copy(update={"status": "failed", "detail": detail, "updated_at": datetime.now(UTC).isoformat()}))

    def stop(self) -> RuntimeLifecycleState:
        state = self.load()
        return self.save(state.model_copy(update={"status": "not_installed", "detail": "Runtime stopped; standard mode remains available", "updated_at": datetime.now(UTC).isoformat()}))

    def restart(self) -> RuntimeLifecycleState:
        self.stop()
        return self.start()

    def rollback(self) -> RuntimeLifecycleState:
        state = self.load()
        return self.save(state.model_copy(update={"status": "not_installed", "detail": "Rollback completed; no active full runtime remains", "updated_at": datetime.now(UTC).isoformat()}))


class TerminalSession:
    def __init__(self, cwd: Path, shell: str, execution_profile: str, timeout_seconds: int):
        self.session_id = uuid.uuid4().hex
        self.cwd = cwd
        self.shell = shell
        self.execution_profile = execution_profile
        self.timeout_seconds = timeout_seconds
        self.created_at = datetime.now(UTC).isoformat()
        self.status = "blocked"
        self.process: subprocess.Popen | None = None
        self.output = bytearray()
        self.lock = threading.RLock()


def terminal_hardline(input_bytes: bytes) -> tuple[bool, str | None]:
    text = input_bytes.decode("utf-8", errors="replace").lower()
    normalized = " ".join(text.split())
    blocked = (
        "rm -rf /" in normalized
        or "rm -rf /*" in normalized
        or normalized.startswith("mkfs")
        or " dd if=" in f" {normalized}" and " of=/dev/" in normalized
        or "shutdown" in normalized
        or "poweroff" in normalized
        or "reboot" in normalized
        or ":(){ :|:& };:" in normalized
        or "base64 " in normalized and "| sh" in normalized
        or "eval $(" in normalized
    )
    return (False, "Terminal hardline blocked a destructive or encoded command") if blocked else (True, None)


class TerminalService:
    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root.resolve()
        self.workspace_root.mkdir(parents=True, exist_ok=True)
        self.sessions: dict[str, TerminalSession] = {}
        self.lock = threading.RLock()

    def confined_cwd(self, cwd: str) -> Path:
        candidate = (self.workspace_root / cwd).resolve() if not Path(cwd).is_absolute() else Path(cwd).resolve()
        if candidate != self.workspace_root and self.workspace_root not in candidate.parents:
            raise ValueError("Working directory escapes workspace")
        candidate.mkdir(parents=True, exist_ok=True)
        if not candidate.is_dir():
            raise ValueError("Working directory is not a directory")
        return candidate

    def create(self, cwd: str, shell: str, columns: int, rows: int, execution_profile: str, timeout_seconds: int) -> TerminalSession:
        if execution_profile not in {"android-sandbox", "managed-runtime", "paired-device", "cloud-provider"}:
            raise ValueError("Unsupported execution profile")
        if execution_profile != "android-sandbox":
            raise PermissionError("Managed runtime terminal is not implemented: only app-sandbox terminals are currently available; paired and cloud terminals require authorization infrastructure")
        root = self.confined_cwd(cwd)
        if os.name == "nt":
            shell_path = shutil.which(shell) or os.environ.get("COMSPEC") or shutil.which("cmd.exe")
            if not shell_path:
                raise RuntimeError("No Windows shell binary is available")
            argv = [shell_path, "/K"]
        else:
            shell_path = shutil.which(shell) or shutil.which("sh")
            if not shell_path:
                raise RuntimeError("No shell binary is available")
            argv = [shell_path, "-i"]
        session = TerminalSession(root, shell_path, execution_profile, timeout_seconds)
        session.process = subprocess.Popen(
            argv,
            cwd=root,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**os.environ, "TERM": "xterm-256color"},
        )
        session.status = "running"
        with self.lock:
            self.sessions[session.session_id] = session
        thread = threading.Thread(target=self._drain, args=(session,), daemon=True)
        thread.start()
        return session

    def _drain(self, session: TerminalSession) -> None:
        if session.process is None:
            return
        while session.process.poll() is None:
            try:
                chunks = session.process.stdout.read1(4096) if hasattr(session.process.stdout, "read1") else session.process.stdout.read(4096)
                if chunks:
                    with session.lock:
                        session.output.extend(chunks)
                        if len(session.output) > 10_000_000:
                            del session.output[:-10_000_000]
                else:
                    break
            except (OSError, ValueError):
                break
        session.status = "exited"

    def read(self, session_id: str) -> tuple[dict, bytes]:
        with self.lock:
            session = self.sessions.get(session_id)
        if session is None:
            raise KeyError("Unknown terminal session")
        if session.process is not None:
            session.status = "exited" if session.process.poll() is not None else "running"
        with session.lock:
            payload = {
                "session_id": session.session_id,
                "status": session.status,
                "exit_code": session.process.poll() if session.process is not None else None,
            }
            return payload, bytes(session.output)

    def write(self, session_id: str, input_b64: str) -> None:
        with self.lock:
            session = self.sessions.get(session_id)
        if session is None:
            raise KeyError("Unknown terminal session")
        if session.process is None or session.process.poll() is not None:
            raise RuntimeError("Terminal session is not running")
        try:
            data = base64.b64decode(input_b64, validate=True)
        except Exception as exc:
            raise ValueError("input_b64 must contain valid base64") from exc
        allowed, reason = terminal_hardline(data)
        if not allowed:
            raise PermissionError(reason)
        session.process.stdin.write(data)
        session.process.stdin.flush()

    def resize(self, session_id: str, columns: int, rows: int) -> None:
        with self.lock:
            session = self.sessions.get(session_id)
        if session is None:
            raise KeyError("Unknown terminal session")

    def terminate(self, session_id: str) -> None:
        with self.lock:
            session = self.sessions.pop(session_id, None)
        if session is None:
            return
        if session.process is not None and session.process.poll() is None:
            session.process.terminate()
            try:
                session.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                session.process.kill()
        session.status = "exited"
