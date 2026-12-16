from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image


EXPRESSIONS = [
    "neutral",
    "happy",
    "thinking",
    "focus",
    "concerned",
    "intrigued",
    "surprised",
    "laughing",
    "proud",
    "sleep",
    "unimpressed",
    "wise-smirk",
]
PROFILES = ("mordecai", "morticia")


def validate(root: Path) -> list[str]:
    failures: list[str] = []
    for profile in PROFILES:
        profile_dir = root / profile
        svg_files = sorted(profile_dir.glob("*.svg"))
        if len(svg_files) != 12:
            failures.append(f"{profile}: expected 12 SVGs, found {len(svg_files)}")
        for expression in EXPRESSIONS:
            asset = profile_dir / f"{expression}.svg"
            if not asset.is_file():
                failures.append(f"{profile}/{expression}.svg: missing")
                continue
            try:
                raw = asset.read_bytes()
                ET.fromstring(raw)
                text = raw.decode("utf-8")
                match = re.search(r'data:image/(png|jpeg);base64,([^"\']+)', text, re.IGNORECASE)
                if not match:
                    failures.append(f"{profile}/{expression}.svg: embedded image missing")
                    continue
                decoded = base64.b64decode(match.group(2), validate=True)
                image = Image.open(io.BytesIO(decoded))
                image.verify()
                image = Image.open(io.BytesIO(decoded))
                if image.size != (1024, 1024):
                    failures.append(f"{profile}/{expression}.svg: size={image.size}")
                if image.format not in {"PNG", "JPEG"}:
                    failures.append(f"{profile}/{expression}.svg: format={image.format}")
                print(
                    f"{profile}/{expression}.svg "
                    f"bytes={len(raw)} "
                    f"embedded={image.format}:{image.size[0]}x{image.size[1]} "
                    f"sha256={hashlib.sha256(raw).hexdigest()}"
                )
            except Exception as exc:
                failures.append(f"{profile}/{expression}.svg: {exc}")
    all_assets = [asset for profile in PROFILES for asset in (root / profile).glob("*.svg")]
    if len(all_assets) != 24:
        failures.append(f"expected exactly 24 production SVGs, found {len(all_assets)}")
    hashes: dict[str, str] = {}
    for asset in all_assets:
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()
        previous = hashes.get(digest)
        if previous:
            failures.append(f"duplicate production artwork: {previous} and {asset.as_posix()}")
        else:
            hashes[digest] = asset.as_posix()
    counts = {
        "neutral": 8, "proud": 8, "concerned": 8, "unimpressed": 8, "sleep": 8,
        "happy": 12, "intrigued": 12, "thinking": 12, "wise-smirk": 12, "laughing": 16,
        "surprised": 16, "focus": 12,
    }
    for profile in PROFILES:
        for expression, frame_count in counts.items():
            sheet = root / "sprites" / profile / f"{expression}.png"
            if not sheet.is_file():
                failures.append(f"sprite sheet missing: {profile}/{expression}.png")
                continue
            try:
                with Image.open(sheet) as image:
                    if image.size != (256 * frame_count, 256):
                        failures.append(
                            f"sprite sheet size invalid: {profile}/{expression}.png={image.size}"
                        )
                    frame_hashes = set()
                    for frame in range(frame_count):
                        frame_bytes = image.crop(
                            (frame * 256, 0, (frame + 1) * 256, 256)
                        ).tobytes()
                        frame_hashes.add(hashlib.sha256(frame_bytes).hexdigest())
                    if len(frame_hashes) != frame_count:
                        failures.append(
                            f"sprite sheet has duplicate frames: {profile}/{expression}.png "
                            f"{len(frame_hashes)} unique of {frame_count}"
                        )
            except Exception as exc:
                failures.append(f"sprite sheet malformed: {profile}/{expression}.png: {exc}")
    return failures


def main() -> int:
    root = Path("assets/avatar").resolve()
    failures = validate(root)
    manifest = {"total_svg_count": 0, "profiles": {}}
    for profile in PROFILES:
        entries = []
        for asset in sorted((root / profile).glob("*.svg")):
            raw = asset.read_bytes()
            entries.append({
                "expression": asset.stem,
                "path": asset.relative_to(root.parent).as_posix(),
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            })
        manifest["profiles"][profile] = entries
        manifest["total_svg_count"] += len(entries)
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if failures:
        print("AVATAR_ASSET_VALIDATION_FAILED", file=sys.stderr)
        for failure in failures:
            print(failure, file=sys.stderr)
        return 1
    print("AVATAR_ASSET_VALIDATION_OK: 24/24")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
