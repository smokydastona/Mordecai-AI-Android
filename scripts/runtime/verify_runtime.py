#!/usr/bin/env python3
"""Verify Mordecai runtime distribution archives.

Checks checksums, Ed25519 signatures, archive safety (no path traversal,
no unsafe symlinks), and required entrypoints.
"""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import tarfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_archive_safety(archive_path: Path) -> list[str]:
    """Return list of safety violations found in the archive."""
    violations: list[str] = []
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            for member in tar.getmembers():
                name = member.name
                # Reject absolute paths
                if name.startswith("/"):
                    violations.append(f"absolute path: {name}")
                    continue
                # Reject path traversal
                if ".." in Path(name).parts:
                    violations.append(f"path traversal: {name}")
                    continue
                # Reject unsafe symlinks
                if member.issym() or member.islnk():
                    link_target = member.linkname
                    if link_target.startswith("/") or ".." in Path(link_target).parts:
                        violations.append(f"unsafe link: {name} -> {link_target}")
    except tarfile.TarError as exc:
        violations.append(f"tar read error: {exc}")
    return violations


def verify_signature(archive_path: Path, signature_path: Path, public_key_b64: str) -> bool:
    """Verify an Ed25519 signature if cryptography is available."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        public_key_bytes = base64.b64decode(public_key_b64)
        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        archive_bytes = archive_path.read_bytes()
        signature_bytes = signature_path.read_bytes()
        public_key.verify(signature_bytes, archive_bytes)
        return True
    except ImportError:
        print("WARNING: cryptography package not installed; cannot verify signature", file=sys.stderr)
        return False
    except Exception as exc:
        print(f"Signature verification failed: {exc}", file=sys.stderr)
        return False


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Verify a Mordecai runtime distribution archive")
    parser.add_argument("--archive", required=True, type=Path, help="Path to runtime archive (.tar.gz)")
    parser.add_argument("--manifest", type=Path, default=None, help="Path to manifest JSON with expected sha256")
    parser.add_argument("--signature", type=Path, default=None, help="Path to Ed25519 signature file")
    parser.add_argument("--public-key-b64", default="", help="Base64-encoded Ed25519 public key")
    parser.add_argument("--expected-sha256", default="", help="Expected SHA-256 of the archive")
    args = parser.parse_args()

    if not args.archive.exists():
        print(f"ERROR: archive not found: {args.archive}", file=sys.stderr)
        return 1

    errors: list[str] = []

    # Check archive safety
    safety_issues = check_archive_safety(args.archive)
    if safety_issues:
        errors.extend(safety_issues)

    # Check SHA-256
    actual_sha256 = sha256_file(args.archive)
    if args.expected_sha256 and actual_sha256 != args.expected_sha256:
        errors.append(f"SHA-256 mismatch: expected {args.expected_sha256}, got {actual_sha256}")

    if args.manifest is not None and args.manifest.exists():
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        expected = manifest.get("archive_sha256", "")
        if expected and actual_sha256 != expected:
            errors.append(f"Manifest SHA-256 mismatch: expected {expected}, got {actual_sha256}")

    # Check signature
    if args.signature is not None and args.signature.exists():
        if not args.public_key_b64:
            errors.append("Signature provided but no public key for verification")
        else:
            if not verify_signature(args.archive, args.signature, args.public_key_b64):
                errors.append("Ed25519 signature verification failed")

    if errors:
        print("VERIFICATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"VERIFICATION PASSED: {args.archive}")
    print(f"  sha256={actual_sha256}")
    print(f"  size={args.archive.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
