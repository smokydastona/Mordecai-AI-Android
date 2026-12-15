from __future__ import annotations

import hashlib
import shutil
import subprocess
import xml.etree.ElementTree as ET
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
            try:
                if not file.is_file():
                    continue
                target = file.resolve(strict=True)
                if project not in target.parents:
                    return {"status": "blocked", "detail": "Search file resolves outside project", "items": [],
                            "pagination": {"total": 0, "offset": 0, "limit": 0, "count": 0}}
                if target.stat().st_size > 10 * 1024 * 1024:
                    continue
                with target.open("rb") as handle:
                    data = handle.read(10 * 1024 * 1024 + 1)
                if len(data) > 10 * 1024 * 1024:
                    continue
                text = data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
            except (OSError, RuntimeError) as exc:
                return {"status": "failed", "detail": f"Cannot search project file: {exc}", "items": [],
                        "pagination": {"total": 0, "offset": 0, "limit": 0, "count": 0}}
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

    def method_context(self, project: Path, smali_file: str, signature: str) -> dict[str, Any]:
        """Return bounded source and invocation evidence for one decoded Smali method."""
        project = project.resolve()
        if not self._inside(project) or not project.is_dir():
            return {"status": "blocked", "detail": "Project is missing or outside workspace"}
        if not (project / "apktool.yml").is_file() and not (project / "AndroidManifest.xml").is_file():
            return {"status": "blocked", "detail": "Decoded APK manifest and apktool.yml are missing"}
        relative = Path(smali_file)
        if (
            not smali_file or "\x00" in smali_file or relative.is_absolute() or relative.drive
            or ".." in relative.parts or relative.suffix.lower() != ".smali"
        ):
            return {"status": "blocked", "detail": "A project-relative Smali file is required"}
        if not signature or len(signature) > 512 or any(char.isspace() for char in signature):
            return {"status": "blocked", "detail": "A method signature without whitespace is required"}
        try:
            target = (project / relative).resolve(strict=True)
            if project not in target.parents or not target.is_file():
                return {"status": "blocked", "detail": "Smali file is missing or outside project"}
            with target.open("rb") as handle:
                data = handle.read(256 * 1024 + 1)
        except (OSError, RuntimeError) as exc:
            return {"status": "failed", "detail": f"Cannot read Smali file: {exc}"}
        if len(data) > 256 * 1024:
            return {"status": "blocked", "detail": "Smali file exceeds 256 KiB"}

        lines = data.decode("utf-8", errors="replace").splitlines()
        starts = []
        for index, line in enumerate(lines):
            parts = line.partition("#")[0].split()
            if len(parts) >= 2 and parts[0] == ".method" and parts[-1] == signature:
                starts.append(index)
        if not starts:
            return {"status": "not_found", "detail": "Method signature was not found"}
        if len(starts) != 1:
            return {"status": "failed", "detail": "Method signature is ambiguous"}
        start = starts[0]
        end = None
        for index in range(start + 1, len(lines)):
            directive = lines[index].partition("#")[0].strip()
            if directive == ".end method":
                end = index
                break
            if directive.split()[:1] == [".method"]:
                break
        if end is None:
            return {"status": "failed", "detail": "Method has no closing directive"}
        source = "\n".join(lines[start:end + 1])
        if len(source.encode("utf-8")) > 64 * 1024:
            return {"status": "blocked", "detail": "Method exceeds 64 KiB"}
        references = [
            {"line": index + 1, "instruction": lines[index].strip()}
            for index in range(start + 1, end)
            if lines[index].strip().startswith("invoke-")
        ]
        return {
            "status": "measured",
            "file": relative.as_posix(),
            "signature": signature,
            "start_line": start + 1,
            "end_line": end + 1,
            "source": source,
            "references": references[:100],
            "references_truncated": len(references) > 100,
            "limitations": ["Static Smali only; calls and strings do not establish runtime behavior or intent."],
        }

    def _manifest_summary(self, project: Path, manifest: Path) -> tuple[dict[str, Any], str]:
        if not manifest.exists():
            return {"status": "not_found", "detail": "Decoded manifest is missing"}, ""
        try:
            target = manifest.resolve(strict=True)
            if project not in target.parents or not target.is_file():
                return {"status": "blocked", "detail": "Manifest is outside the project"}, ""
            with target.open("rb") as handle:
                data = handle.read(256 * 1024 + 1)
        except (OSError, RuntimeError) as exc:
            return {"status": "failed", "detail": f"Cannot read manifest: {exc}"}, ""
        if len(data) > 256 * 1024:
            return {"status": "blocked", "detail": "Manifest exceeds 256 KiB"}, ""
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return {"status": "failed", "detail": "Manifest is not UTF-8"}, ""
        if "\x00" in text or "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
            return {"status": "blocked", "detail": "Manifest contains unsupported XML declarations"}, ""
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            return {"status": "failed", "detail": f"Invalid manifest XML: {exc}"}, text
        if root.tag != "manifest":
            return {"status": "failed", "detail": "XML root is not manifest"}, text

        ns = "{http://schemas.android.com/apk/res/android}"
        permissions = [
            node.get(ns + "name")
            for node in root
            if node.tag in {"uses-permission", "uses-permission-sdk-23"} and node.get(ns + "name") is not None
        ]
        application = root.find("application")
        components: list[dict[str, Any]] = []
        if application is not None:
            for node in application:
                if node.tag not in {"activity", "activity-alias", "service", "receiver", "provider"}:
                    continue
                launcher = any(
                    any(action.get(ns + "name") == "android.intent.action.MAIN" for action in filt.findall("action"))
                    and any(category.get(ns + "name") == "android.intent.category.LAUNCHER" for category in filt.findall("category"))
                    for filt in node.findall("intent-filter")
                )
                components.append({
                    "type": node.tag,
                    "name": node.get(ns + "name"),
                    "exported": node.get(ns + "exported"),
                    "enabled": node.get(ns + "enabled"),
                    "launcher_filter": launcher,
                })
        return {
            "status": "measured",
            "package": root.get("package"),
            "permissions": permissions[:200],
            "permission_count": len(permissions),
            "permissions_truncated": len(permissions) > 200,
            "application": {
                name: application.get(ns + name) if application is not None else None
                for name in ("debuggable", "allowBackup", "usesCleartextTraffic")
            },
            "components": components[:200],
            "component_count": len(components),
            "components_truncated": len(components) > 200,
        }, text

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
        manifest_summary, manifest_text = self._manifest_summary(project, manifest)
        manifest_excerpt = manifest_text[:100_000]
        if manifest_text:
            evidence.append("workspace:AndroidManifest.xml")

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
        apktool_metadata = ""
        metadata_status = "not_found"
        metadata_detail = "Decoded apktool.yml is missing"
        if apktool_yml.is_file():
            try:
                target = apktool_yml.resolve(strict=True)
                if project not in target.parents:
                    metadata_status = "blocked"
                    metadata_detail = "apktool.yml resolves outside project"
                else:
                    with target.open("rb") as handle:
                        text = handle.read(80_004).decode("utf-8", errors="replace")
                    apktool_metadata = text.replace("\r\n", "\n").replace("\r", "\n")[:20_000]
                    metadata_status = "measured"
                    metadata_detail = ""
                    evidence.append("workspace:apktool.yml")
            except (OSError, RuntimeError) as exc:
                metadata_status = "failed"
                metadata_detail = f"Cannot read apktool.yml: {exc}"

        return {
            "status": "measured",
            "project": str(project),
            "manifest_present": manifest.is_file(),
            "manifest_summary": manifest_summary,
            "apktool_metadata_present": apktool_yml.is_file(),
            "apktool_metadata": apktool_metadata,
            "apktool_metadata_status": metadata_status,
            "apktool_metadata_detail": metadata_detail,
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
                "Manifest values are declared attributes, not effective runtime settings; absent values remain unknown",
            ],
        }
