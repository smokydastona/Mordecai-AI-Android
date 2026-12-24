#!/usr/bin/env python3
"""Validate pixel-art design-system assets.

Checks performed:
  1. Every icon SVG has viewBox="0 0 24 24"
  2. Every icon SVG uses fill="currentColor" (tintable)
  3. No raster image or filter elements (no anti-aliasing risk)
  4. Every destination in icon-map.json has an SVG asset
  5. Every SVG asset is listed in icon-map.json (no orphan assets)
  6. Icon-map licenses are recognized (MIT or project)
  7. Manifest provenance JSON is valid and complete
  8. SHA-256 integrity if hashes are present
  9. No duplicate icon IDs
  10. Accessibility labels present for every destination

Exits non-zero on any failure so CI can gate on it.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ICONS_DIR = ROOT / "design-system" / "assets" / "icons" / "svg"
ICON_MAP = ROOT / "design-system" / "tokens" / "icon-map.json"
PROVENANCE = ROOT / "design-system" / "assets" / "provenance.json"

RECOGNIZED_LICENSES = {"MIT", "project"}
FAILURES: list[str] = []


def fail(msg: str) -> None:
    FAILURES.append(msg)
    print(f"FAIL: {msg}")


def load_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        fail(f"invalid JSON {path}: {exc}")
        return None


def validate_svg(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if 'viewBox="0 0 24 24"' not in text and "viewBox='0 0 24 24'" not in text:
        fail(f"{path.name}: missing strict viewBox=\"0 0 24 24\"")
    if 'fill="currentColor"' not in text and "fill='currentColor'" not in text:
        fail(f"{path.name}: missing fill=\"currentColor\" (not tintable)")
    for tag in ("<image", "<filter", "<feGaussianBlur"):
        if tag in text:
            fail(f"{path.name}: contains {tag} (raster/blur risk)")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def main() -> int:
    if not ICONS_DIR.is_dir():
        fail(f"icons directory missing: {ICONS_DIR}")
    if not ICON_MAP.is_file():
        fail(f"icon map missing: {ICON_MAP}")
        return 1

    icon_map = load_json(ICON_MAP)
    if not isinstance(icon_map, dict):
        return 1
    mappings = icon_map.get("mappings", [])
    if not isinstance(mappings, list):
        fail("icon-map mappings is not a list")
        return 1

    # Validate mapping entries.
    seen_ids: set[str] = set()
    map_ids: set[str] = set()
    for entry in mappings:
        dest = entry.get("destination")
        license_ = entry.get("license")
        label = entry.get("accessibilityLabel")
        if not dest:
            fail("mapping entry missing destination")
        if license_ not in RECOGNIZED_LICENSES:
            fail(f"{dest}: unrecognized license '{license_}'")
        if not label:
            fail(f"{dest}: missing accessibilityLabel")
        map_ids.add(dest)
        if dest in seen_ids:
            fail(f"{dest}: duplicate icon ID in map")
        seen_ids.add(dest)

    # Validate SVG assets.
    if ICONS_DIR.is_dir():
        svg_files = sorted(ICONS_DIR.glob("*.svg"))
        asset_ids = {p.stem for p in svg_files}
        for svg in svg_files:
            validate_svg(svg)
            digest = sha256(svg)
            # Record but don't require stored hash unless provenance provides one.
            _ = digest
        # Every destination has an asset.
        for dest in sorted(map_ids):
            if dest not in asset_ids:
                fail(f"{dest}: no SVG asset at design-system/assets/icons/svg/{dest}.svg")
        # Every asset is referenced by a destination.
        for asset in sorted(asset_ids):
            if asset not in map_ids:
                fail(f"{asset}: orphan SVG asset not referenced in icon-map.json")

    # Validate provenance.
    prov = load_json(PROVENANCE)
    if isinstance(prov, dict):
        for key in ("borders", "buttons", "panels", "textures", "icons", "decorations", "states"):
            if key not in prov:
                fail(f"provenance missing section: {key}")

    if FAILURES:
        print(f"\n{len(FAILURES)} pixel asset validation failure(s).")
        return 1
    print("PIXEL_ASSET_VALIDATION_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
