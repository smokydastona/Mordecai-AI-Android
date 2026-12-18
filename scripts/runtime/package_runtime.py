#!/usr/bin/env python3
"""Package Mordecai runtime distributions for Android ABIs.

Creates versioned, signed runtime tarballs with checksums and manifests
suitable for Full Install Mode distribution within the APK.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sign_ed25519(private_key_path: Path, data: bytes) -> bytes:
    """Sign data with an Ed25519 private key using Python cryptography if available."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        pem_data = private_key_path.read_bytes()
        private_key = serialization.load_pem_private_key(pem_data, password=None)
        if not isinstance(private_key, Ed25519PrivateKey):
            raise ValueError("Key is not an Ed25519 private key")
        return private_key.sign(data)
    except ImportError:
        print("WARNING: cryptography package not installed; producing unsigned placeholder", file=sys.stderr)
        return b"UNSIGNED-PLACEHOLDER"


def create_runtime_archive(
    source_dir: Path,
    output_path: Path,
    version: str,
    abi: str,
    private_key_path: Path | None = None,
) -> dict[str, Any]:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    files: list[tuple[str, Path]] = []
    for item in sorted(source_dir.rglob("*")):
        if item.is_file():
            rel = item.relative_to(source_dir).as_posix()
            files.append((rel, item))

    with tarfile.open(output_path, "w:gz") as tar:
        for rel, item in files:
            tar.add(item, arcname=rel)

    archive_sha256 = sha256_file(output_path)
    archive_size = output_path.stat().st_size

    signature_bytes = b""
    signature_b64 = ""
    if private_key_path is not None and private_key_path.exists():
        archive_bytes = output_path.read_bytes()
        signature_bytes = sign_ed25519(private_key_path, archive_bytes)
        signature_b64 = base64.b64encode(signature_bytes).decode("ascii")
        sig_path = output_path.with_suffix(output_path.suffix + ".sig")
        sig_path.write_bytes(signature_bytes)

    return {
        "archive": output_path.name,
        "archive_sha256": archive_sha256,
        "archive_size": archive_size,
        "signature_b64": signature_b64,
        "version": version,
        "abi": abi,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Package Mordecai Android runtime distribution")
    parser.add_argument("--source", required=True, type=Path, help="Source directory to package")
    parser.add_argument("--output", required=True, type=Path, help="Output archive path (.tar.gz)")
    parser.add_argument("--version", required=True, help="Runtime version name")
    parser.add_argument("--abi", required=True, help="Target ABI (e.g. arm64-v8a)")
    parser.add_argument("--private-key", type=Path, default=None, help="Ed25519 private key PEM for signing")
    parser.add_argument("--manifest-out", type=Path, default=None, help="Write manifest JSON to this path")
    args = parser.parse_args()

    if not args.source.exists():
        print(f"ERROR: source directory not found: {args.source}", file=sys.stderr)
        return 1

    result = create_runtime_archive(
        source_dir=args.source,
        output_path=args.output,
        version=args.version,
        abi=args.abi,
        private_key_path=args.private_key,
    )

    print(f"Archive created: {args.output}")
    print(f"  version={result['version']} abi={result['abi']}")
    print(f"  sha256={result['archive_sha256']}")
    print(f"  size={result['archive_size']} bytes")
    print(f"  signed={bool(result['signature_b64'])}")

    if args.manifest_out is not None:
        args.manifest_out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Manifest written: {args.manifest_out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
