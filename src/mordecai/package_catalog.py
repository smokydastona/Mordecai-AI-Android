from __future__ import annotations

import platform
import shutil
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class PackageRecord:
    name: str
    category: str
    description: str
    executable: str | None
    status: str
    architecture: str
    source: str
    install_supported: bool


CORE_PACKAGES = (
    ("git", "vcs", "Distributed source control", "git"),
    ("python", "runtime", "Python interpreter", "python"),
    ("pip", "runtime", "Python package installer", "pip"),
    ("node", "runtime", "Node.js JavaScript runtime", "node"),
    ("npm", "runtime", "Node package manager", "npm"),
    ("clang", "compiler", "C/C++ compiler", "clang"),
    ("cmake", "build", "CMake build system", "cmake"),
    ("ninja", "build", "Ninja build system", "ninja"),
    ("make", "build", "Make build system", "make"),
    ("rustc", "compiler", "Rust compiler", "rustc"),
    ("cargo", "build", "Rust package manager", "cargo"),
    ("go", "compiler", "Go toolchain", "go"),
    ("java", "runtime", "Java runtime", "java"),
    ("javac", "compiler", "Java compiler", "javac"),
    ("gradle", "build", "Gradle build system", "gradle"),
    ("ssh", "network", "OpenSSH client", "ssh"),
    ("scp", "network", "Secure copy", "scp"),
    ("curl", "network", "HTTP transfer utility", "curl"),
    ("wget", "network", "HTTP download utility", "wget"),
    ("jq", "data", "JSON processor", "jq"),
    ("zip", "archive", "ZIP archive utility", "zip"),
    ("unzip", "archive", "ZIP extraction utility", "unzip"),
    ("tar", "archive", "Tar archive utility", "tar"),
    ("zstd", "archive", "Zstandard compression", "zstd"),
)


def architecture() -> str:
    machine = platform.machine().lower()
    if machine in {"amd64", "x86_64"}: return "x86_64"
    if machine in {"arm64", "aarch64"}: return "arm64-v8a"
    if machine.startswith("armv7") or machine.startswith("arm"): return "armeabi-v7a"
    return machine or "unknown"


def package_catalog() -> list[dict]:
    records: list[PackageRecord] = []
    for name, category, description, executable in CORE_PACKAGES:
        resolved = shutil.which(executable)
        records.append(PackageRecord(
            name=name,
            category=category,
            description=description,
            executable=resolved,
            status="available" if resolved else "missing",
            architecture=architecture(),
            source="host-or-sandbox-discovery",
            install_supported=False,
        ))
    return [asdict(record) for record in records]


def package_status(name: str) -> dict:
    clean = name.strip().lower()
    for record in package_catalog():
        if record["name"] == clean:
            return record
    return {
        "name": clean,
        "category": "unknown",
        "description": "Unknown package",
        "executable": None,
        "status": "unknown",
        "architecture": architecture(),
        "source": "host-or-sandbox-discovery",
        "install_supported": False,
    }


def package_install_result(name: str, approved: bool) -> dict:
    record = package_status(name)
    if not approved:
        return {"status": "approval_required", "package": record, "detail": "Package installation requires explicit approval"}
    if record["status"] == "available":
        return {"status": "already_available", "package": record, "detail": "Package executable is already available"}
    return {"status": "blocked", "package": record, "detail": "No compatible app-managed runtime package repository is configured"}
