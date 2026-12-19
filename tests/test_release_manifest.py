from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.release.generate_manifest import sha256


def test_release_manifest_signature(tmp_path: Path):
    if shutil.which("openssl") is None:
        pytest.skip("OpenSSL Ed25519 tooling is unavailable on this workstation")
    apk = tmp_path / "mordecai.apk"
    apk.write_bytes(b"actual-test-apk")
    private_key = tmp_path / "private.pem"
    public_key = tmp_path / "public.pem"
    subprocess.run(["openssl", "genpkey", "-algorithm", "Ed25519", "-out", str(private_key)], check=True, capture_output=True)
    subprocess.run(["openssl", "pkey", "-in", str(private_key), "-pubout", "-out", str(public_key)], check=True, capture_output=True)

    manifest = tmp_path / "manifest.json"
    signature = tmp_path / "manifest.sig"
    result = subprocess.run([
        sys.executable,
        "scripts/release/generate_manifest.py",
        "--apk", str(apk),
        "--asset-url", "https://github.com/example/releases/download/v1/mordecai.apk",
        "--version", "1.0.0",
        "--version-code", "100",
        "--commit", "4c5838d66ccb5e6140c7bcbe3a10b0d0b035b505",
        "--channel", "stable",
        "--repository", "smokydastona/Mordecai-AI-Android",
        "--signing-certificate-sha256", "a" * 64,
        "--private-key", str(private_key),
        "--output", str(manifest),
        "--signature", str(signature),
    ], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr

    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["schema"] == "mordecai-release/v1"
    assert payload["repository"] == "smokydastona/Mordecai-AI-Android"
    assert payload["apkAssetName"] == apk.name
    assert payload["apkSha256"] == sha256(apk)
    assert payload["signingCertificateSha256"] == "a" * 64

    verify = subprocess.run([
        "openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(public_key), "-rawin",
        "-in", str(manifest), "-sigfile", str(signature),
    ], capture_output=True, text=True)
    assert verify.returncode == 0, verify.stderr
