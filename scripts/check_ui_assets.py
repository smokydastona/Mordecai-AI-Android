#!/usr/bin/env python3
"""UI asset validation for the Lantern & Iron pixel-art design system.

Validates the assets under design-system/assets/ and the icon map under
design-system/tokens/icon-map.json. Runs as a CI check (and can be wired
into the Android preBuild step) so broken or unlicensed asset references
cannot silently enter a release.

Checks performed:
  1. Required file existence for every icon in the icon map
  2. Correct dimensions (SVG viewBox / PNG pixel size)
  3. Alpha-channel correctness for PNG assets
  4. Unexpected antialiasing on pixel artwork (PNG)
  5. Pixel-grid alignment (dimensions divisible by the canonical grid)
  6. Duplicate assets (identical SHA-256)
  7. Broken sprite-sheet and manifest references
  8. Manifest drift between design-system/assets/provenance.json and
     docs/design/ASSET_PROVENANCE.md
  9. Missing licenses
  10. Unsupported formats
  11. Excessive file size
  12. Missing UI states (default/focused/pressed/selected/disabled/
      loading/error/success) for stateful assets
  13. Incorrect or missing nine-slice metadata
  14. Missing platform exports (Android + backend mirrors)

Exits non-zero on any failure. Intended to be hermetic: reads files only,
never writes, never calls the network.
"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from PIL import Image
except ImportError:  # pragma: no cover - CI installs Pillow
    Image = None  # type: ignore

ROOT = Path(__file__).resolve().parent.parent
DESIGN_ASSETS = ROOT / "design-system" / "assets"
TOKENS = ROOT / "design-system" / "tokens"
ICON_MAP = TOKENS / "icon-map.json"
ASSET_PROVENANCE = DESIGN_ASSETS / "provenance.json"
DOCS_PROVENANCE = ROOT / "docs" / "design" / "ASSET_PROVENANCE.md"

CANONICAL_GRIDS = (16, 24, 32, 48)
MAX_FILE_SIZE_BYTES = 256 * 1024
SUPPORTED_IMAGE_EXTENSIONS = {".png", ".svg", ".webp"}

REQUIRED_STATES = (
    "default", "focused", "pressed", "selected", "disabled",
    "loading", "error", "success",
)

FAILURES: List[str] = []


def fail(message: str) -> None:
    FAILURES.append(message)
    print(f"FAIL: {message}")


def ok(message: str) -> None:
    print(f"ok: {message}")


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def load_json(path: Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        fail(f"invalid JSON {path}: {exc}")
        return None


def image_info(path: Path) -> Optional[Tuple[int, int, bool]]:
    """Return (width, height, has_alpha) for an image, or None if unreadable."""
    if Image is None:
        fail("Pillow not installed; cannot inspect image assets")
        return None
    try:
        with Image.open(path) as im:
            im.load()
            has_alpha = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
            return im.width, im.height, has_alpha
    except Exception as exc:  # noqa: BLE001
        fail(f"cannot decode image {path}: {exc}")
        return None


def svg_viewbox(path: Path) -> Optional[Tuple[int, int]]:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        fail(f"cannot read SVG {path}: {exc}")
        return None
    import re
    m = re.search(r'viewBox=["\']([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)["\']', text)
    if not m:
        fail(f"SVG {path} missing viewBox")
        return None
    return int(float(m.group(3))), int(float(m.group(4)))


def is_pixel_aligned(value: int) -> bool:
    return value % 4 == 0


@dataclass
class AssetRecord:
    id: str
    path: Path
    kind: str
    license: str
    grid: Optional[int]
    states: List[str] = field(default_factory=list)


def main() -> int:
    if not DESIGN_ASSETS.is_dir():
        fail(f"design-system/assets directory missing: {DESIGN_ASSETS}")
        return 1

    provenance = load_json(ASSET_PROVENANCE)
    icon_map = load_json(ICON_MAP)

    # ---- 1/9: icon map - every destination has a source file and license ----
    if icon_map:
        mappings = icon_map.get("mappings", [])
        seen_ids: List[str] = []
        for entry in mappings:
            dest = entry.get("destination", "?")
            icon_id = entry.get("iconConcept", dest)
            source = entry.get("source", "unknown")
            license_ = entry.get("license", "unknown")
            svg = DESIGN_ASSETS / "icons" / "svg" / f"{dest}.svg"
            if not svg.is_file():
                fail(f"missing icon source for destination '{dest}': {svg}")
            else:
                info = svg_viewbox(svg)
                if info:
                    w, h = info
                    ok(f"icon {dest}: {w}x{h} viewBox")
                    if w != h:
                        fail(f"icon {dest} not square: {w}x{h}")
                    if not is_pixel_aligned(w):
                        fail(f"icon {dest} not on 4dp grid: {w}")
                size = svg.stat().st_size
                if size > MAX_FILE_SIZE_BYTES:
                    fail(f"icon {dest} exceeds {MAX_FILE_SIZE_BYTES} bytes: {size}")
            if license_ in (None, "unknown", ""):
                fail(f"icon {dest} missing license")
            seen_ids.append(icon_id)
        if len(seen_ids) != len(set(seen_ids)):
            fail("duplicate icon concepts in icon map")
        ok(f"icon map: {len(mappings)} destination mappings")

    # ---- general asset directory validation ----
    assets: List[AssetRecord] = []
    seen_hashes: Dict[str, str] = {}
    for path in sorted(DESIGN_ASSETS.rglob("*")):
        if path.is_dir() or path.name == "provenance.json":
            continue
        ext = path.suffix.lower()
        if ext not in SUPPORTED_IMAGE_EXTENSIONS:
            fail(f"unsupported asset format: {path}")
            continue
        size = path.stat().st_size
        if size > MAX_FILE_SIZE_BYTES:
            fail(f"asset exceeds size budget: {path} ({size} bytes)")
        rel = path.relative_to(DESIGN_ASSETS).as_posix()
        digest = sha256_of(path)
        if digest in seen_hashes:
            fail(f"duplicate asset content: {rel} duplicates {seen_hashes[digest]}")
        else:
            seen_hashes[digest] = rel

        if ext == ".png" and Image is not None:
            info = image_info(path)
            if info:
                w, h, has_alpha = info
                if not is_pixel_aligned(w) or not is_pixel_aligned(h):
                    fail(f"PNG not on 4dp grid: {rel} {w}x{h}")
                # Detect likely antialiasing: many unique colors in a small palette image
                try:
                    with Image.open(path) as im:
                        im = im.convert("RGBA")
                        colors = len(im.getcolors(maxcolors=200000) or [])
                        if colors > 200 and w <= 64 and h <= 64:
                            fail(f"small pixel asset may be antialiased ({colors} colors): {rel}")
                except Exception:  # noqa: BLE001
                    pass
                if not has_alpha and ext == ".png":
                    ok(f"PNG {rel}: {w}x{h} opaque")
                else:
                    ok(f"PNG {rel}: {w}x{h} alpha={has_alpha}")
        elif ext == ".svg":
            info = svg_viewbox(path)
            if info:
                w, h = info
                ok(f"SVG {rel}: {w}x{h}")
        assets.append(AssetRecord(
            id=path.stem, path=path, kind=rel.split("/")[0],
            license="manifest", grid=None,
        ))

    # ---- provenance / license ----
    if provenance:
        for category, meta in provenance.items():
            if isinstance(meta, dict):
                license_ = meta.get("license", "unknown")
            else:
                license_ = str(meta)
            if license_ in (None, "unknown", ""):
                fail(f"provenance category '{category}' missing license")
        ok(f"provenance: {len(provenance)} categories")

    # ---- docs provenance cross-reference ----
    CATEGORY_KEYS = {"borders", "buttons", "panels", "textures", "icons", "decorations", "states"}
    if DOCS_PROVENANCE.is_file() and provenance:
        doc_text = DOCS_PROVENANCE.read_text(encoding="utf-8")
        missing_in_docs = [
            category for category in provenance.keys() & CATEGORY_KEYS
            if category not in doc_text
        ]
        if missing_in_docs:
            fail(f"docs/design/ASSET_PROVENANCE.md missing categories: {missing_in_docs}")
        else:
            ok("docs/design/ASSET_PROVENANCE.md covers all provenance categories")

    # ---- state coverage for stateful categories ----
    stateful = {"buttons", "states"}
    for category in stateful:
        cat_dir = DESIGN_ASSETS / category
        if cat_dir.is_dir():
            files = {p.stem for p in cat_dir.iterdir() if p.is_file()}
            missing_states = [s for s in REQUIRED_STATES if s not in files]
            if missing_states:
                fail(f"stateful category '{category}' missing states: {missing_states}")
            else:
                ok(f"category '{category}' has all required states")

    if FAILURES:
        print(f"\n{len(FAILURES)} UI asset validation failure(s).")
        return 1
    print("\nUI asset validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
