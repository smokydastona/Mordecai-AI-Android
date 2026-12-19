#!/usr/bin/env python3
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path


DEFAULT_CHANNEL = "stable"
DEFAULT_PACKAGE_NAME = "ai.mordecai.shell"
DEFAULT_MIN_SDK_VERSION = "26"
DEFAULT_MIN_ANDROID_VERSION = "7.0"
DEFAULT_SUPPORTED_ABIS = ["arm64-v8a", "x86_64", "armeabi-v7a"]

# Largest runtime archive the manifest may reference (2 GiB). Kept in sync with
# ReleaseManifest.MAX_RUNTIME_ASSET_SIZE_BYTES on the Android side.
MAX_RUNTIME_ASSET_SIZE_BYTES = 2_000_000_000

# Hosts allowed to serve release and runtime asset downloads. Matches the
# allowlist enforced by UpdateDownloader / ReleaseManifest.Parser.
ALLOWED_DOWNLOAD_HOSTS = {"github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}

HEX64 = r"^[0-9a-fA-F]{64}$"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_hex64(value: str, field: str) -> str:
    if not value or not re.match(HEX64, value):
        raise SystemExit(f"{field} must be a 64-character hexadecimal SHA-256")
    return value.lower()


def require_download_url(url: str, field: str) -> str:
    if not url.lower().startswith("https://"):
        raise SystemExit(f"{field} must use HTTPS: {url}")
    from urllib.parse import urlparse

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_DOWNLOAD_HOSTS:
        raise SystemExit(f"{field} host is not allowlisted: {host}")
    return url


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate the Mordecai signed release manifest (schema mordecai-release/v1)"
    )
    parser.add_argument("--apk", required=True, type=Path, help="Release APK file")
    parser.add_argument("--asset-url", required=True, help="HTTPS download URL of the APK release asset")
    parser.add_argument("--version", required=True, help="Semantic version name, for example 1.0.0")
    parser.add_argument("--version-code", required=True, type=int, help="Integer version code")
    parser.add_argument("--commit", required=True, help="Git commit SHA this release was built from")
    parser.add_argument(
        "--channel",
        choices=["stable", "beta", "nightly"],
        default=DEFAULT_CHANNEL,
        help="Release channel",
    )
    parser.add_argument(
        "--repository",
        required=True,
        help="Repository identity, for example owner/repository",
    )
    parser.add_argument(
        "--package-name",
        default=DEFAULT_PACKAGE_NAME,
        help="Application package identifier",
    )
    parser.add_argument(
        "--min-sdk-version",
        default=DEFAULT_MIN_SDK_VERSION,
        help="Minimum supported Android API level",
    )
    parser.add_argument(
        "--signing-certificate-sha256",
        required=True,
        help="SHA-256 of the APK signing certificate",
    )
    parser.add_argument(
        "--publication-timestamp",
        default=None,
        help="ISO-8601 publication timestamp (defaults to now)",
    )
    parser.add_argument(
        "--supported-abis",
        action="append",
        default=None,
        help="Supported runtime ABI (repeatable)",
    )
    parser.add_argument(
        "--requires-root",
        action="store_true",
        default=False,
        help="Runtime requires root",
    )
    parser.add_argument(
        "--requires-termux",
        action="store_true",
        default=False,
        help="Runtime requires Termux",
    )
    parser.add_argument(
        "--min-android-version",
        default=DEFAULT_MIN_ANDROID_VERSION,
        help="Minimum Android version string",
    )
    # Optional runtime asset. When present, runtime signature metadata is also
    # required: an asset without verifiable signatures is rejected by the app.
    parser.add_argument("--runtime-asset-name", default=None)
    parser.add_argument("--runtime-asset-url", default=None)
    parser.add_argument("--runtime-asset-size", type=int, default=None)
    parser.add_argument("--runtime-asset-sha256", default=None)
    parser.add_argument("--runtime-signature-b64", default=None)
    parser.add_argument("--runtime-checksums-sha256", default=None)
    parser.add_argument("--private-key", required=True, type=Path, help="Ed25519 private key file")
    parser.add_argument("--output", required=True, type=Path, help="Manifest output path")
    parser.add_argument("--signature", required=True, type=Path, help="Ed25519 signature output path")
    parser.add_argument("--release-notes", default="")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    apk = args.apk.resolve()
    if not apk.is_file():
        raise SystemExit(f"APK not found: {apk}")
    private_key = args.private_key.resolve()
    if not private_key.is_file():
        raise SystemExit(f"Ed25519 private key not found: {private_key}")

    signing_cert = require_hex64(args.signing_certificate_sha256, "--signing-certificate-sha256")
    require_download_url(args.asset_url, "--asset-url")
    if args.publication_timestamp is None:
        publication_timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        publication_timestamp = args.publication_timestamp

    supported_abis = args.supported_abis if args.supported_abis is not None else list(DEFAULT_SUPPORTED_ABIS)
    if not supported_abis:
        raise SystemExit("--supported-abis must not be empty")

    runtime_asset = None
    runtime_signatures = None
    runtime_asset_fields = (
        ("--runtime-asset-name", args.runtime_asset_name),
        ("--runtime-asset-url", args.runtime_asset_url),
        ("--runtime-asset-size", args.runtime_asset_size),
        ("--runtime-asset-sha256", args.runtime_asset_sha256),
    )
    if any(value is not None for _, value in runtime_asset_fields):
        missing = [name for name, value in runtime_asset_fields if value is None]
        if missing:
            raise SystemExit(f"runtime asset requires all of: {', '.join(missing)}")
        if args.runtime_asset_size <= 0 or args.runtime_asset_size > MAX_RUNTIME_ASSET_SIZE_BYTES:
            raise SystemExit(
                f"--runtime-asset-size must be between 1 and {MAX_RUNTIME_ASSET_SIZE_BYTES} bytes"
            )
        require_download_url(args.runtime_asset_url, "--runtime-asset-url")
        asset_sha = require_hex64(args.runtime_asset_sha256, "--runtime-asset-sha256")
        runtime_asset = {
            "assetName": args.runtime_asset_name,
            "downloadUrl": args.runtime_asset_url,
            "assetSize": args.runtime_asset_size,
            "assetSha256": asset_sha,
        }
        if args.runtime_signature_b64 is None or args.runtime_checksums_sha256 is None:
            raise SystemExit(
                "--runtime-signature-b64 and --runtime-checksums-sha256 are required when publishing a runtime asset"
            )
        runtime_signatures = {
            "ed25519SignatureB64": args.runtime_signature_b64,
            "checksumsSha256": require_hex64(args.runtime_checksums_sha256, "--runtime-checksums-sha256"),
        }
    elif args.runtime_signature_b64 is not None or args.runtime_checksums_sha256 is not None:
        raise SystemExit("runtime signature metadata requires a runtime asset")

    manifest = {
        "schema": "mordecai-release/v1",
        "repository": args.repository,
        "channel": args.channel,
        "versionName": args.version,
        "versionCode": args.version_code,
        "commitSha": args.commit,
        "publicationTimestamp": publication_timestamp,
        "apkAssetName": apk.name,
        "apkAssetSize": apk.stat().st_size,
        "apkSha256": sha256(apk),
        "signingCertificateSha256": signing_cert,
        "packageName": args.package_name,
        "minSdkVersion": args.min_sdk_version,
        "runtimeCompatibility": {
            "supportedAbis": supported_abis,
            "requiresRoot": args.requires_root,
            "requiresTermux": args.requires_termux,
            "minAndroidVersion": args.min_android_version,
        },
    }
    if runtime_asset is not None:
        manifest["runtimeAsset"] = runtime_asset
        manifest["runtimeSignatures"] = runtime_signatures

    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(canonical)

    # Ed25519 is signed with OpenSSL over the raw manifest bytes; the private key
    # never leaves the release signing filesystem/secrets.
    result = subprocess.run(
        [
            "openssl", "pkeyutl", "-sign", "-inkey", str(private_key), "-rawin",
            "-in", str(args.output), "-out", str(args.signature),
        ],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(result.stderr.decode("utf-8", errors="replace"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
