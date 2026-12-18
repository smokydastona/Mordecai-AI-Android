#!/usr/bin/env python3
"""Build runtime distribution manifests for Mordecai Android runtime.

Generates versioned, signed manifests describing runtime distribution assets:
ABI, checksums, signatures, entrypoints, health checks, and dependency locks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent.parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_manifest(
    version: str,
    abi: str,
    archive_path: Path,
    signature_path: Path | None,
    channel: str = "stable",
    min_android_version: str = "7.0",
    schema_version: int = 1,
) -> dict[str, Any]:
    archive_sha256 = sha256_file(archive_path)
    archive_size = archive_path.stat().st_size

    signature_b64 = ""
    if signature_path is not None and signature_path.exists():
        import base64

        signature_b64 = base64.b64encode(signature_path.read_bytes()).decode("ascii")

    manifest = {
        "schema_version": schema_version,
        "schema": "mordecai-runtime/v1",
        "repository": "https://github.com/smokydastona/Mordecai-AI-Android",
        "channel": channel,
        "version_name": version,
        "version_code": int(datetime.now(tz=timezone.utc).timestamp()),
        "commit_sha": "",
        "publication_timestamp": datetime.now(tz=timezone.utc).isoformat(),
        "abi": abi,
        "min_android_version": min_android_version,
        "archive_asset_name": archive_path.name,
        "archive_asset_size": archive_size,
        "archive_sha256": archive_sha256,
        "archive_signature_b64": signature_b64,
        "package_identifier": "ai.mordecai.shell",
        "runtime_compatibility": {
            "abi": abi,
            "supported_abis": ["arm64-v8a", "x86_64", "armeabi-v7a"],
            "requires_root": False,
            "requires_termux": False,
            "native_backend": "embedded-cpython",
        },
        "entrypoint": "bin/mordecai-backend",
        "health_check": "http://127.0.0.1:8000/health",
        "startup_script": "scripts/runtime/start_backend.sh",
        "shutdown_script": "scripts/runtime/stop_backend.sh",
        "checksums": {
            "archive_sha256": archive_sha256,
        },
        "signatures": {
            "ed25519_signature_b64": signature_b64,
        },
    }
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Mordecai runtime distribution manifest")
    parser.add_argument("--version", required=True, help="Runtime version name (e.g. 1.0.0)")
    parser.add_argument("--abi", required=True, help="Target ABI (e.g. arm64-v8a)")
    parser.add_argument("--archive", required=True, type=Path, help="Path to runtime archive (.tar.gz)")
    parser.add_argument("--signature", type=Path, default=None, help="Path to Ed25519 signature file")
    parser.add_argument("--channel", default="stable", choices=["stable", "beta", "nightly"])
    parser.add_argument("--min-android", default="7.0", dest="min_android", help="Minimum Android version")
    parser.add_argument("--commit", default="", help="Git commit SHA")
    parser.add_argument("--output", required=True, type=Path, help="Output manifest JSON path")
    args = parser.parse_args()

    if not args.archive.exists():
        print(f"ERROR: archive not found: {args.archive}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)

    manifest = build_manifest(
        version=args.version,
        abi=args.abi,
        archive_path=args.archive,
        signature_path=args.signature,
        channel=args.channel,
        min_android_version=args.min_android,
    )
    manifest["commit_sha"] = args.commit

    args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Manifest written: {args.output}")
    print(f"  archive_sha256={manifest['archive_sha256']}")
    print(f"  size={manifest['archive_asset_size']} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
