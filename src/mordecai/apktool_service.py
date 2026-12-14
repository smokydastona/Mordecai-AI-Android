from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path
from typing import Any


class ApktoolService:
    """Workspace-confined apktool decode/build adapter; no shell interpolation."""

    def __init__(self, workspace: Path, executable: str | None = None, max_bytes: int = 500 * 1024 * 1024):
        self.workspace = workspace.resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.executable = executable or shutil.which("apktool")
        self.max_bytes = max_bytes

    def _inside(self, path: Path) -> bool:
        candidate = path.resolve()
        return candidate == self.workspace or self.workspace in candidate.parents

    def _sha256(self, path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _binary(self) -> str | None:
        if not self.executable:
            return None
        candidate = Path(self.executable)
        if candidate.is_file():
            return str(candidate.resolve())
        resolved = shutil.which(self.executable)
        return resolved

    def decode(self, apk: Path, output: Path, authorized: bool = False) -> dict[str, Any]:
        if not authorized:
            return {"status": "approval_required", "detail": "APK decode requires explicit authorization"}
        apk = apk.resolve()
        output = output.resolve()
        if not self._inside(apk) or not self._inside(output):
            return {"status": "blocked", "detail": "APK or output escapes workspace"}
        if not apk.is_file():
            return {"status": "blocked", "detail": "APK is missing"}
        if apk.stat().st_size > self.max_bytes:
            return {"status": "blocked", "detail": "APK exceeds size limit"}
        binary = self._binary()
        if not binary:
            return {"status": "blocked", "detail": "apktool executable unavailable"}
        output.parent.mkdir(parents=True, exist_ok=True)
        result = subprocess.run([binary, "d", "-f", str(apk), "-o", str(output)], text=True, capture_output=True, timeout=300, check=False)
        if result.returncode != 0:
            return {"status": "failed", "exit_code": result.returncode, "stderr": result.stderr[:4000], "output": str(output)}
        return {"status": "verified", "apk_sha256": self._sha256(apk), "output": str(output), "exit_code": 0}

    def build(self, project: Path, authorized: bool = False) -> dict[str, Any]:
        if not authorized:
            return {"status": "approval_required", "detail": "APK build requires explicit authorization"}
        project = project.resolve()
        if not self._inside(project) or not project.is_dir():
            return {"status": "blocked", "detail": "Project is missing or outside workspace"}
        if not (project / "apktool.yml").is_file():
            return {"status": "blocked", "detail": "Decoded apktool.yml is missing"}
        binary = self._binary()
        if not binary:
            return {"status": "blocked", "detail": "apktool executable unavailable"}
        result = subprocess.run([binary, "b", str(project)], text=True, capture_output=True, timeout=300, check=False)
        if result.returncode != 0:
            return {"status": "failed", "exit_code": result.returncode, "stderr": result.stderr[:4000]}
        return {"status": "completed", "exit_code": 0, "project": str(project)}

    def search(self, project: Path, pattern: str, offset: int = 0, count: int = 100) -> dict[str, Any]:
        project = project.resolve()
        if not self._inside(project) or not project.is_dir():
            return {"status": "blocked", "items": [], "pagination": {"total": 0, "offset": 0, "limit": 0, "count": 0}}
        if not pattern or len(pattern) > 1000:
            return {"status": "blocked", "items": [], "pagination": {"total": 0, "offset": 0, "limit": 0, "count": 0}}
        offset = max(0, min(offset, 1_000_000))
        count = max(0, min(count, 10_000))
        matches: list[dict[str, object]] = []
        for file in project.rglob("*"):
            if not file.is_file() or file.stat().st_size > 10 * 1024 * 1024:
                continue
            try:
                text = file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if pattern in text:
                matches.append({"path": file.relative_to(project).as_posix(), "pattern": pattern})
        if count == 0:
            effective = min(100, max(0, len(matches) - offset))
        else:
            effective = min(count, max(0, len(matches) - offset))
        paginated = matches[offset:offset + effective]
        return {
            "status": "measured",
            "items": paginated,
            "pagination": {"total": len(matches), "offset": offset, "limit": effective, "count": len(paginated), "has_more": offset + effective < len(matches)},
        }
