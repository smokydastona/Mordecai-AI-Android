#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate the Mordecai signed release manifest")
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--asset-url", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--version-code", required=True, type=int)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--channel", choices=["stable", "prerelease"], default="stable")
    parser.add_argument("--private-key", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--signature", required=True, type=Path)
    parser.add_argument("--release-notes", default="")
    args = parser.parse_args()

    apk = args.apk.resolve()
    if not apk.is_file():
        raise SystemExit(f"APK not found: {apk}")
    private_key = args.private_key.resolve()
    if not private_key.is_file():
        raise SystemExit(f"Ed25519 private key not found: {private_key}")

    manifest = {
        "schema": "mordecai-release/v1",
        "version": args.version,
        "versionCode": args.version_code,
        "commit": args.commit,
        "channel": args.channel,
        "minimumAndroidApi": 26,
        "assets": [{
            "name": apk.name,
            "type": "application",
            "architecture": "universal",
            "size": apk.stat().st_size,
            "sha256": sha256(apk),
            "url": args.asset_url,
        }],
        "releaseNotes": args.release_notes,
    }

    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(canonical)

    # Ed25519 is signed with OpenSSL; the private key never leaves Actions secrets/filesystem.
    result = subprocess.run([
        "openssl", "pkeyutl", "-sign", "-inkey", str(private_key), "-rawin",
        "-in", str(args.output), "-out", str(args.signature)
    ], capture_output=True, check=False)
    if result.returncode != 0:
        raise SystemExit(result.stderr.decode("utf-8", errors="replace"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
