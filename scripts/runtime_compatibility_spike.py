#!/usr/bin/env python3
from __future__ import annotations

import json
import platform
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def dependency_names() -> list[str]:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    names: list[str] = []
    capture = False
    for line in text.splitlines():
        if line.strip() == "dependencies = [":
            capture = True
            continue
        if capture and line.strip() == "]":
            break
        if capture:
            value = line.strip().strip(',"')
            if value:
                names.append(value)
    return names


def import_check(module: str) -> dict:
    result = subprocess.run([shutil.which("python") or "python", "-c", f"import {module}; print('ok')"], cwd=ROOT, capture_output=True, text=True, timeout=30)
    return {"module": module, "exitCode": result.returncode, "verified": result.returncode == 0, "stdout": result.stdout.strip(), "stderr": result.stderr.strip()[-2000:]}


def run() -> dict:
    dependencies = dependency_names()
    imports = [import_check(name) for name in ("fastapi", "uvicorn", "pydantic", "httpx")]
    return {
        "schema": "mordecai-runtime-spike/v1",
        "hostPlatform": platform.platform(),
        "hostArchitecture": platform.machine(),
        "dependencies": dependencies,
        "importChecks": imports,
        "options": {
            "chaquopy": {
                "status": "PARTIAL",
                "finding": "No Chaquopy Gradle/plugin integration and no Android ABI/native-wheel matrix is configured.",
                "blockers": ["No verified Chaquopy build", "No Android native dependency matrix", "No full-backend emulator smoke"],
            },
            "embeddedCpython": {
                "status": "BLOCKED",
                "finding": "No NDK/JNI CPython package, bootstrapping implementation or architecture asset is present.",
                "blockers": ["No CPython Android package", "No dependency wheel inventory", "No process/Python bridge", "No health smoke"],
            },
            "applicationManagedLinuxUserland": {
                "status": "BLOCKED",
                "finding": "No maintained Android-compatible Linux userland, execution layer or package manifest is proven.",
                "blockers": ["No userland package", "No architecture package manifest", "No startup/storage/rollback acceptance"],
            },
        },
        "decision": "NOT_SELECTED",
        "reason": "No Android-compatible packaged backend has passed the dependency and process smoke matrix.",
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
