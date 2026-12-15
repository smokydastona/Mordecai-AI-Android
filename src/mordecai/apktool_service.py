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

    def inspect(self, project: Path) -> dict[str, Any]:
        """Produce a bounded, read-only structural report for a decoded APK project."""
        project = project.resolve()
        if not self._inside(project) or not project.is_dir():
            return {"status": "blocked", "detail": "Project is missing or outside workspace", "findings": [], "evidence": []}

        manifest = project / "AndroidManifest.xml"
        apktool_yml = project / "apktool.yml"
        if not manifest.is_file() and not apktool_yml.is_file():
            return {"status": "blocked", "detail": "Decoded APK manifest and apktool.yml are missing", "findings": [], "evidence": []}

        findings: list[dict[str, str]] = []
        evidence: list[str] = []
        manifest_excerpt = ""
        if manifest.is_file():
            try:
                manifest_excerpt = manifest.read_text(encoding="utf-8", errors="replace")[:100_000]
                evidence.append("workspace:AndroidManifest.xml")
            except OSError:
                manifest_excerpt = ""

        smali_files = 0
        native_files = 0
        resource_files = 0
        for candidate in project.rglob("*"):
            if not candidate.is_file():
                continue
            if candidate.stat().st_size > 50 * 1024 * 1024:
                continue
            relative = candidate.relative_to(project).as_posix().lower()
            if relative.startswith("smali") and candidate.suffix.lower() == ".smali":
                smali_files += 1
            if relative.startswith("lib/"):
                native_files += 1
            if relative.startswith("res/"):
                resource_files += 1
            if smali_files + native_files + resource_files > 100_000:
                break

        if "uses-permission" in manifest_excerpt:
            findings.append({"category": "manifest", "finding": "Manifest declares permissions; exact purpose requires cross-reference", "confidence": "reported"})
        if "<application" in manifest_excerpt:
            findings.append({"category": "manifest", "finding": "Application component structure is present", "confidence": "reported"})
        if native_files:
            findings.append({"category": "native_binary", "finding": f"Native library files observed: {native_files}", "confidence": "verified"})
            evidence.append("workspace:lib/**")
        if smali_files:
            findings.append({"category": "smali", "finding": f"Smali source files observed: {smali_files}", "confidence": "verified"})
            evidence.append("workspace:smali*/**")
        if apktool_yml.is_file():
            evidence.append("workspace:apktool.yml")

        apktool_metadata = ""
        if apktool_yml.is_file():
            try:
                apktool_metadata = apktool_yml.read_text(encoding="utf-8", errors="replace")[:20_000]
            except OSError:
                apktool_metadata = ""

        return {
            "status": "measured",
            "project": str(project),
            "manifest_present": manifest.is_file(),
            "apktool_metadata_present": apktool_yml.is_file(),
            "apktool_metadata": apktool_metadata,
            "counts": {
                "smali_files": smali_files,
                "native_files": native_files,
                "resource_files": resource_files,
            },
            "findings": findings,
            "evidence": evidence,
            "limitations": [
                "Static structure only; dynamic behavior, exploitability and runtime intent are not established",
                "Manifest extraction is not a substitute for signing, ABI, DEX or binary verification",
            ],
        }
