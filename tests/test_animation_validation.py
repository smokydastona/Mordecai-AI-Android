"""Tests for the animation quality validator (scripts/check_avatar_assets.py).

Covers intentional failure cases per Phase 3:
- repeated identical frames
- incorrect frame dimensions
- missing frames / missing files
- incorrect manifest counts
- corrupt image data
- incorrect asset hashes
- static / nearly static sequences
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

# Make scripts/ importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from check_avatar_assets import (  # noqa: E402
    EXPRESSIONS,
    FRAME_SIZE,
    PROFILES,
    validate_sequence,
    validate_manifest,
)
from animation.validate_all import (  # noqa: E402
    validate_sequence as validate_general_sequence,
)

EXPRESSION_LIST = list(EXPRESSIONS)


def _make_sheet(tmp_path: Path, frames, name="sheet.png", size=FRAME_SIZE) -> Path:
    """Build a horizontal sprite sheet from a list of PIL images."""
    sheet = Image.new("RGBA", (size * len(frames), size), (0, 0, 0, 0))
    for i, frame in enumerate(frames):
        sheet.paste(frame.convert("RGBA"), (i * size, 0), frame.convert("RGBA"))
    p = tmp_path / name
    sheet.save(p)
    return p


def _opaque_frame(size=FRAME_SIZE, cx=128, cy=128, r=40):
    """A small opaque disc (character-ish blob) on a transparent background."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    for y in range(size):
        for x in range(size):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                px[x, y] = (200, 150, 100, 255)
    return img


def _moved_frame(size=FRAME_SIZE, dy=0, r=40):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    cx, cy = 128, 128 + dy
    for y in range(size):
        for x in range(size):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                px[x, y] = (200, 150, 100, 255)
    return img


def test_repeated_identical_frames_are_static(tmp_path):
    """A sequence of identical frames is excessively static (no motion)."""
    frames = [_opaque_frame() for _ in range(16)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence(
        "mordecai",
        "neutral",
        sheet,
        {"sha256": hashlib.sha256(sheet.read_bytes()).hexdigest()},
    )
    assert result.checks["file_exists"] is True
    assert result.checks["decodable"] is True
    assert result.checks["dimensions"] is True
    assert result.checks["frame_count"] is True
    assert result.checks["meaningful_motion"] is False or result.static_sequence is True


def test_incorrect_dimensions_rejected(tmp_path):
    """A sheet with wrong dimensions fails the dimensions check."""
    frames = [_opaque_frame(size=128) for _ in range(16)]
    sheet = _make_sheet(tmp_path, frames, size=128)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert result.checks["dimensions"] is False


def test_missing_file_rejected(tmp_path):
    """A missing animation file fails the file_exists check."""
    missing = tmp_path / "does_not_exist.png"
    result = validate_sequence("mordecai", "neutral", missing, {})
    assert result.checks["file_exists"] is False


def test_corrupt_image_rejected(tmp_path):
    """Corrupt image data fails the decodable check."""
    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not a png file at all")
    result = validate_sequence("mordecai", "neutral", corrupt, {})
    assert result.checks["decodable"] is False


def test_incorrect_asset_hash_rejected(tmp_path):
    """A sha256 that does not match the file fails integrity."""
    frames = [_opaque_frame() for _ in range(16)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {"sha256": "0" * 64})
    assert result.checks["sha256_integrity"] is False


def test_nearly_static_sequence_flagged(tmp_path):
    """A sequence with almost no movement fails meaningful motion."""
    frames = [_moved_frame(dy=0) for _ in range(16)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert result.checks["meaningful_motion"] is False or result.static_sequence is True


def test_moving_sequence_passes_motion(tmp_path):
    """A sequence with genuine movement passes meaningful motion."""
    frames = [_moved_frame(dy=offset) for offset in range(-4, 12)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert result.checks["meaningful_motion"] is True
    assert result.static_sequence is False


def test_manifest_incorrect_counts_rejected(tmp_path):
    """Manifest entries with wrong frame counts are rejected."""
    manifest = {
        "frame_size": FRAME_SIZE,
        "frames_per_expression": 16,
        "layout": "horizontal",
        "profiles": {
            "mordecai": {
                e: {"frames": 8, "frame_size": FRAME_SIZE, "path": f"avatar/sprites/mordecai/{e}.png", "sha256": "x"}
                for e in EXPRESSION_LIST
            },
            "morticia": {
                e: {"frames": 16, "frame_size": FRAME_SIZE, "path": f"avatar/sprites/morticia/{e}.png", "sha256": "x"}
                for e in EXPRESSION_LIST
            },
        },
    }
    mpath = tmp_path / "sprite-manifest.json"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")
    _, failures = validate_manifest(mpath)
    assert any("frames=8" in f for f in failures)


def test_manifest_missing_expression_rejected(tmp_path):
    """A manifest missing an expression is rejected."""
    manifest = {
        "frame_size": FRAME_SIZE,
        "frames_per_expression": 16,
        "layout": "horizontal",
        "profiles": {
            "mordecai": {
                e: {"frames": 16, "frame_size": FRAME_SIZE, "path": f"avatar/sprites/mordecai/{e}.png", "sha256": "x"}
                for e in EXPRESSION_LIST
                if e != "neutral"
            },
            "morticia": {
                e: {"frames": 16, "frame_size": FRAME_SIZE, "path": f"avatar/sprites/morticia/{e}.png", "sha256": "x"}
                for e in EXPRESSION_LIST
            },
        },
    }
    mpath = tmp_path / "sprite-manifest.json"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")
    _, failures = validate_manifest(mpath)
    assert any("missing" in f.lower() or "neutral" in f for f in failures)


def test_loop_closure_duplicate_rejected(tmp_path):
    """Frame 15 mirroring frame 0 (loop closure) IS flagged as a duplicate."""
    frames = [_moved_frame(dy=offset) for offset in range(15)]
    frames.append(frames[0])
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert result.first_last_duplicate is True
    assert len(result.duplicate_frames) > 0
    assert result.checks["no_duplicates"] is False


def test_consecutive_duplicate_frames_rejected(tmp_path):
    """Two identical consecutive frames are rejected."""
    frames = [_moved_frame(dy=offset) for offset in range(15)]
    frames.append(frames[-1])
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert len(result.duplicate_frames) > 0
    assert result.checks["no_duplicates"] is False


def test_nonconsecutive_duplicate_frames_rejected(tmp_path):
    """Two identical nonconsecutive frames are rejected."""
    frames = [_moved_frame(dy=offset) for offset in range(15)]
    frames.append(frames[3])
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert len(result.duplicate_frames) > 0
    assert result.checks["no_duplicates"] is False


def test_one_pixel_flicker_rejected(tmp_path):
    """One-pixel flicker unrelated to subject is rejected as trivial."""
    base = _opaque_frame()
    flicker = _opaque_frame()
    px = flicker.load()
    px[10, 10] = (201, 150, 100, 255)
    frames = [base] + [flicker] + [_moved_frame(dy=i) for i in range(1, 14)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert len(result.trivial_changes) > 0 or result.checks["no_trivial_changes"] is False


def test_alpha_zero_rgb_changes_rejected(tmp_path):
    """Transparent RGB changes with identical visible content are rejected."""
    base = _opaque_frame()
    # Same opaque disc, but a transparent pixel carries different RGB.
    alpha_change = base.copy()
    pxp = alpha_change.load()
    pxp[10, 10] = (99, 1, 2, 0)  # transparent pixel, different RGB
    frames = [base] + [alpha_change] + [_moved_frame(dy=i) for i in range(1, 14)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert len(result.trivial_changes) > 0 or result.checks["no_trivial_changes"] is False


def test_global_brightness_only_rejected(tmp_path):
    """Global brightness-only change is rejected as trivial."""
    base = _opaque_frame()
    brighter = _opaque_frame()
    pxb = brighter.load()
    for y in range(FRAME_SIZE):
        for x in range(FRAME_SIZE):
            r, g, b, a = pxb[x, y]
            if a > 10:
                pxb[x, y] = (min(255, r + 10), min(255, g + 10), min(255, b + 10), a)
    frames = [base] + [brighter] + [_moved_frame(dy=i) for i in range(1, 14)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert len(result.trivial_changes) > 0 or result.checks["no_trivial_changes"] is False


def test_genuine_movement_not_flagged_trivial(tmp_path):
    """A sequence with genuine internal movement is not flagged as trivial."""
    frames = [_moved_frame(dy=offset) for offset in range(-4, 12)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert result.checks["meaningful_motion"] is True
    assert result.static_sequence is False
    assert len(result.trivial_changes) == 0


def test_static_body_particle_only_rejected(tmp_path):
    """Static character body with unrelated particle-only motion is rejected."""
    base = _opaque_frame()
    particle_frame = base.copy()
    pxp = particle_frame.load()
    pxp[220, 220] = (255, 255, 255, 255)
    frames = [base] + [particle_frame] + [_moved_frame(dy=i) for i in range(1, 14)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert any("particle" in t for t in result.trivial_changes) or result.checks["no_trivial_changes"] is False


def test_wrong_frame_dimensions_rejected(tmp_path):
    """Frames with incorrect dimensions are rejected."""
    frames = [_opaque_frame(size=128) for _ in range(16)]
    sheet = _make_sheet(tmp_path, frames, size=128)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert result.checks["dimensions"] is False


def test_missing_frames_rejected(tmp_path):
    """A sheet with fewer frames than declared is rejected."""
    frames = [_moved_frame(dy=i) for i in range(8)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert result.checks["frame_count"] is False


def test_corrupt_image_rejected(tmp_path):
    """Corrupt image data fails the decodable check."""
    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not a png file at all")
    result = validate_sequence("mordecai", "neutral", corrupt, {})
    assert result.checks["decodable"] is False


def test_manifest_hash_mismatch_rejected(tmp_path):
    """A sha256 that does not match the file fails integrity."""
    frames = [_moved_frame(dy=i) for i in range(16)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {"sha256": "0" * 64})
    assert result.checks["sha256_integrity"] is False


def test_loop_closure_discontinuity_rejected(tmp_path):
    """Abrupt motion discontinuity between last and first frame is rejected."""
    frames = [_moved_frame(dy=i) for i in range(16)]
    frames[-1] = _moved_frame(dy=100)
    sheet = _make_sheet(tmp_path, frames)
    result = validate_sequence("mordecai", "neutral", sheet, {})
    assert result.loop_closure_discontinuous is True or len(result.discontinuities) > 0


def test_whole_image_translation_rejected(tmp_path):
    """Whole-image translation of the same content is rejected as trivial."""
    base = _opaque_frame()
    translated = Image.new("RGBA", (FRAME_SIZE, FRAME_SIZE), (0, 0, 0, 0))
    px = translated.load()
    pxb = base.load()
    for y in range(FRAME_SIZE):
        for x in range(FRAME_SIZE):
            r, g, b, a = pxb[x, y]
            if a > 10 and y + 4 < FRAME_SIZE:
                px[x, y + 4] = (r, g, b, a)
    frames = [base, translated] + [_moved_frame(dy=i) for i in range(1, 14)]
    sheet = _make_sheet(tmp_path, frames)
    result = validate_general_sequence(
        "avatar/mordecai/neutral",
        "avatar",
        sheet,
        16,
        (FRAME_SIZE * 16, FRAME_SIZE),
    )
    assert any("whole-image translation" in reason for reason in result.trivial_changes)
    assert result.checks["no_trivial_changes"] is False


def test_android_backend_mismatch_rejected(tmp_path):
    """Android and backend sprite copies that disagree by SHA-256 are rejected."""
    frames = [_moved_frame(dy=i) for i in range(16)]
    android = _make_sheet(tmp_path, frames, name="android.png")
    backend = _make_sheet(tmp_path, [_moved_frame(dy=i + 1) for i in range(16)], name="backend.png")
    result = validate_general_sequence(
        "avatar/mordecai/neutral",
        "avatar",
        android,
        16,
        (FRAME_SIZE * 16, FRAME_SIZE),
        android_path=android,
        backend_path=backend,
    )
    assert result.android_backend_mismatch is True
    assert result.checks["android_backend_sync"] is False


def test_manifest_timing_metadata_rejected(tmp_path):
    """Malformed frame timing metadata is rejected by the manifest validator."""
    manifest = json.loads(Path("assets/avatar/sprite-manifest.json").read_text(encoding="utf-8"))
    manifest["frames_per_expression"] = 0
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    _loaded, failures = validate_manifest(path)
    assert any("frames_per_expression invalid" in failure for failure in failures)


def test_manifest_missing_expression_mapping_rejected(tmp_path):
    """A manifest missing an expression mapping is rejected."""
    manifest = json.loads(Path("assets/avatar/sprite-manifest.json").read_text(encoding="utf-8"))
    del manifest["profiles"]["mordecai"]["concerned"]
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    _loaded, failures = validate_manifest(path)
    assert any("mordecai" in failure and "missing" in failure for failure in failures)


def test_general_validator_broken_loop_closure_rejected(tmp_path):
    """A large final-to-first jump fails loop-closure continuity."""
    frames = [_moved_frame(dy=i) for i in range(16)]
    frames[-1] = _moved_frame(dy=100)
    sheet = _make_sheet(tmp_path, frames)
    result = validate_general_sequence(
        "avatar/mordecai/neutral",
        "avatar",
        sheet,
        16,
        (FRAME_SIZE * 16, FRAME_SIZE),
    )
    assert result.loop_closure_discontinuous is True
    assert result.checks["loop_closure_continuous"] is False


def test_shipped_avatar_sheets_have_384_unique_frames():
    """All shipped avatar sheets contain 16 unique frames per expression."""
    manifest_path = Path("assets/avatar/sprite-manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sheet_hashes = set()
    total_frames = 0

    for profile, entries in manifest["profiles"].items():
        for expression, entry in entries.items():
            path = Path("assets") / entry["path"]
            with Image.open(path) as sheet:
                assert sheet.size == (4096, 256), (profile, expression, sheet.size)
                frame_hashes = []
                for index in range(16):
                    frame = sheet.crop((index * 256, 0, (index + 1) * 256, 256)).convert("RGBA")
                    frame_hashes.append(hashlib.sha256(frame.tobytes()).hexdigest())
                assert len(set(frame_hashes)) == 16, f"duplicate frame in {profile}/{expression}"
                assert frame_hashes[0] != frame_hashes[-1], f"duplicate loop endpoint in {profile}/{expression}"
                sheet_hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
                total_frames += len(frame_hashes)

    assert total_frames == 384
    assert len(sheet_hashes) == 24


def test_avatar_expression_recipes_are_distinct_per_profile():
    """Each profile has a distinct motion recipe for every expression."""
    from generate_avatar_sprites import mordecai_recipes, morticia_recipes

    for profile, recipes in (("mordecai", mordecai_recipes()), ("morticia", morticia_recipes())):
        signatures = [repr(recipes[expression]) for expression in EXPRESSIONS]
        assert len(signatures) == 12, profile
        assert len(set(signatures)) == 12, f"duplicate motion recipe in {profile}"
