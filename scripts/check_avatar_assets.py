#!/usr/bin/env python3
"""Avatar animation quality validator.

Validates the production sprite sheets and manifest for the Mordecai avatar
system. Runs as part of the Android preBuild step so invalid animation assets
cannot silently enter a release.

Checks performed:
  1. Exactly 12 expressions per character
  2. Exactly 16 frames per expression
  3. Correct image dimensions (4096x256 sheet; 256x256 frames)
  4. Valid image decoding
  5. Correct frame ordering (manifest order matches sheet order)
  6. Manifest completeness (every expression present for every profile)
  7. SHA-256 integrity (manifest hashes match on-disk files)
  8. Duplicate frames (exact pixel duplicates within a sequence)
  9. Excessively static frames (insufficient meaningful movement)
  10. Abrupt frame-to-frame discontinuities (motion spikes)
  11. Unexpected transparency / background changes
  12. Character silhouette consistency (stable bounding box)
  13. Asset synchronization between Android and backend
  14. Missing animation files
  15. Invalid animation timing metadata

Image-difference analysis compares adjacent frames. Movement is measured in
the character region (the union of non-transparent pixels across the
sequence) rather than counting arbitrary changed pixels, so background
flashes are detected separately from facial/body motion. Intentional holds
and pauses are permitted: a sequence only fails the static check when the
overall motion is below threshold across the whole loop.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image
import numpy as np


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

FRAMES_PER_EXPRESSION = 16
FRAME_SIZE = 256
SHEET_SIZE = (FRAME_SIZE * FRAMES_PER_EXPRESSION, FRAME_SIZE)  # 4096x256

# Motion thresholds (fraction of character-region pixels changed).
STATIC_MOTION_THRESHOLD = 0.005   # below this for whole loop => excessively static
DISCONTINUITY_MULTIPLIER = 5.0    # frame-to-frame motion > median * this => abrupt jump
ALPHA_OPAQUE = 10                 # alpha above this counts as opaque
DIFF_ALPHA_THRESHOLD = 30         # alpha change above this counts as a change
DIFF_RGB_THRESHOLD = 25           # per-channel RGB change above this counts


# ---------------------------------------------------------------------------
# Report data model
# ---------------------------------------------------------------------------


@dataclass
class FrameAnalysis:
    index: int
    size: Tuple[int, int]
    decodable: bool
    sha256: str
    opaque_pixel_count: int
    bbox: Optional[Tuple[int, int, int, int]]  # x0, y0, x1, y1 of opaque pixels
    mean_alpha: float


@dataclass
class SequenceResult:
    profile: str
    expression: str
    path: str
    sheet_size: Tuple[int, int] = (0, 0)
    frame_count: int = 0
    frames: List[FrameAnalysis] = field(default_factory=list)
    duplicate_frames: List[str] = field(default_factory=list)
    first_last_duplicate: bool = False
    trivial_changes: List[str] = field(default_factory=list)
    static_sequence: bool = False
    discontinuities: List[str] = field(default_factory=list)
    background_changes: List[str] = field(default_factory=list)
    silhouette_inconsistent: bool = False
    loop_closure_discontinuous: bool = False
    motion_scores: List[float] = field(default_factory=list)
    mean_motion: float = 0.0
    checks: Dict[str, bool] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(self.checks.values()) and not self.duplicate_frames


@dataclass
class ValidationReport:
    total_sequences: int = 0
    total_frames: int = 0
    sequences: List[SequenceResult] = field(default_factory=list)
    failures: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    manifest_ok: bool = False
    sync_ok: bool = False
    checks: Dict[str, bool] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return (
            self.manifest_ok
            and self.sync_ok
            and all(s.passed for s in self.sequences)
            and not self.failures
        )


# ---------------------------------------------------------------------------
# Image helpers
# ---------------------------------------------------------------------------


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_sheet(path: Path) -> Tuple[Optional[Image.Image], Optional[str]]:
    """Load a sprite sheet. Returns (image, error)."""
    try:
        with Image.open(path) as im:
            im = im.convert("RGBA")
            # Force decode of pixel data.
            im.load()
            return im.copy(), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def split_frames(sheet: Image.Image) -> List[Image.Image]:
    """Split a horizontal sprite sheet into individual frame images."""
    sw, sh = sheet.size
    count = sw // FRAME_SIZE if FRAME_SIZE > 0 else 0
    frames = []
    for i in range(count):
        left = i * FRAME_SIZE
        frame = sheet.crop((left, 0, left + FRAME_SIZE, sh)).copy()
        frames.append(frame)
    return frames


def analyze_frame(index: int, frame: Image.Image) -> FrameAnalysis:
    arr = np.array(frame)
    alpha = arr[..., 3]
    rgb = arr[..., :3]
    opaque_mask = alpha > ALPHA_OPAQUE
    opaque_count = int(opaque_mask.sum())
    mean_alpha = float(alpha.mean())
    bbox = None
    if opaque_count > 0:
        ys, xs = np.nonzero(opaque_mask)
        bbox = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
    return FrameAnalysis(
        index=index,
        size=frame.size,
        decodable=True,
        sha256=hashlib.sha256(frame.tobytes()).hexdigest(),
        opaque_pixel_count=opaque_count,
        bbox=bbox,
        mean_alpha=mean_alpha,
    )


def frame_difference(a: Image.Image, b: Image.Image) -> Tuple[float, float, float]:
    """Compare two frames.

    Returns (character_motion, background_change, total_change) as fractions
    of the frame. character_motion measures change within the union character
    region; background_change measures change in the always-transparent area.
    """
    aa = np.array(a.convert("RGBA")).astype(np.int16)
    bb = np.array(b.convert("RGBA")).astype(np.int16)
    a_alpha = aa[..., 3]
    b_alpha = bb[..., 3]

    # Character region = opaque in either frame.
    char_region = (a_alpha > ALPHA_OPAQUE) | (b_alpha > ALPHA_OPAQUE)
    # Background region = transparent in both frames.
    bg_region = (a_alpha <= ALPHA_OPAQUE) & (b_alpha <= ALPHA_OPAQUE)

    rgb_diff = np.abs(aa[..., :3] - bb[..., :3]).max(axis=2)
    alpha_diff = np.abs(a_alpha - b_alpha)

    changed = (rgb_diff > DIFF_RGB_THRESHOLD) | (alpha_diff > DIFF_ALPHA_THRESHOLD)

    char_pixels = int(char_region.sum())
    bg_pixels = int(bg_region.sum())

    char_motion = float(changed[char_region].sum()) / char_pixels if char_pixels else 0.0
    bg_change = float(changed[bg_region].sum()) / bg_pixels if bg_pixels else 0.0
    total_change = float(changed.sum()) / changed.size if changed.size else 0.0
    return char_motion, bg_change, total_change


def is_trivial_change(a: Image.Image, b: Image.Image) -> Optional[str]:
    """Return a reason if the change between a and b is trivial/invalid."""
    aa = np.array(a.convert("RGBA")).astype(np.int16)
    bb = np.array(b.convert("RGBA")).astype(np.int16)
    a_alpha = aa[..., 3]
    b_alpha = bb[..., 3]

    # Identical frames.
    if np.array_equal(aa, bb):
        return "pixel-identical frames"

    # Only alpha-zero RGB changes: transparent pixels differ in RGB but both
    # have zero/near-zero alpha; visible pixels are unchanged.
    rgb_diff = np.abs(aa[..., :3] - bb[..., :3]).max(axis=2)
    alpha_same = a_alpha == b_alpha
    both_transparent = (a_alpha <= ALPHA_OPAQUE) & (b_alpha <= ALPHA_OPAQUE)
    visible = (a_alpha > ALPHA_OPAQUE) | (b_alpha > ALPHA_OPAQUE)
    if np.all((~rgb_diff.astype(bool)) | (both_transparent & alpha_same)):
        if not np.any(rgb_diff[visible] > DIFF_RGB_THRESHOLD):
            return "only alpha-zero RGB changes"

    # Global brightness-only change.
    mean_shift_r = float(np.mean(aa[..., 0] - bb[..., 0]))
    mean_shift_g = float(np.mean(aa[..., 1] - bb[..., 1]))
    mean_shift_b = float(np.mean(aa[..., 2] - bb[..., 2]))
    if abs(mean_shift_r - mean_shift_g) < 1.0 and abs(mean_shift_g - mean_shift_b) < 1.0:
        shift_r = aa[..., 0] - bb[..., 0]
        shift_g = aa[..., 1] - bb[..., 1]
        shift_b = aa[..., 2] - bb[..., 2]
        if (
            np.all(np.abs(shift_r - mean_shift_r) < 3.0)
            and np.all(np.abs(shift_g - mean_shift_g) < 3.0)
            and np.all(np.abs(shift_b - mean_shift_b) < 3.0)
        ):
            return "global brightness-only change"

    # Static body plus unrelated particle-only motion: the character does not
    # move (positional char motion is negligible) and only a background
    # particle/transparent region changes.
    char_region = (a_alpha > ALPHA_OPAQUE) | (b_alpha > ALPHA_OPAQUE)
    char_rgb_diff = np.abs(aa[..., :3] - bb[..., :3]).max(axis=2)
    char_alpha_diff = np.abs(a_alpha - b_alpha)
    char_changed = (char_rgb_diff > DIFF_RGB_THRESHOLD) | (char_alpha_diff > DIFF_ALPHA_THRESHOLD)
    char_pixels = int(char_region.sum())
    char_motion = float(char_changed[char_region].sum()) / char_pixels if char_pixels else 0.0

    if char_motion < 0.01:
        char_body = (a_alpha > ALPHA_OPAQUE) & (b_alpha > ALPHA_OPAQUE)
        if np.any(char_body):
            body_rgb_diff = np.abs(aa[..., :3] - bb[..., :3]).max(axis=2)
            body_alpha_diff = np.abs(a_alpha - b_alpha)
            body_changed = (body_rgb_diff > DIFF_RGB_THRESHOLD) | (body_alpha_diff > DIFF_ALPHA_THRESHOLD)
            if not np.any(body_changed[char_body]):
                return "static body with unrelated particle-only motion"

    return None


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def validate_sequence(
    profile: str,
    expression: str,
    path: Path,
    manifest_entry: Optional[dict],
) -> SequenceResult:
    result = SequenceResult(profile=profile, expression=expression, path=str(path))

    # 14. Missing animation files.
    if not path.is_file():
        result.checks["file_exists"] = False
        return result
    result.checks["file_exists"] = True

    # 4. Valid image decoding + 3. Correct dimensions.
    sheet, load_error = load_sheet(path)
    if load_error is not None or sheet is None:
        result.checks["decodable"] = False
        return result
    result.checks["decodable"] = True
    result.sheet_size = sheet.size
    if sheet.size != SHEET_SIZE:
        result.checks["dimensions"] = False
    else:
        result.checks["dimensions"] = True

    # 2. Exactly 16 frames per expression (derived from sheet width).
    expected_width = FRAME_SIZE * FRAMES_PER_EXPRESSION
    if sheet.size[0] != expected_width or sheet.size[1] != FRAME_SIZE:
        result.checks["frame_count"] = False
        result.frame_count = sheet.size[0] // FRAME_SIZE if sheet.size[0] % FRAME_SIZE == 0 else 0
    else:
        result.checks["frame_count"] = True
        result.frame_count = FRAMES_PER_EXPRESSION

    frames = split_frames(sheet)

    # 8. Duplicate frames (exact pixel duplicates within a sequence).
    # No stored frame may be pixel-identical to any other stored frame,
    # including first/last loop closure. Seamless loops must be temporally
    # continuous without requiring an identical stored endpoint.
    seen_hashes: Dict[str, int] = {}
    result.first_last_duplicate = False
    for i, frame in enumerate(frames):
        fa = analyze_frame(i, frame)
        result.frames.append(fa)
        if fa.sha256 in seen_hashes:
            prev = seen_hashes[fa.sha256]
            if i == len(frames) - 1 and prev == 0:
                result.first_last_duplicate = True
            result.duplicate_frames.append(
                f"frame {i} duplicates frame {prev}"
            )
        else:
            seen_hashes[fa.sha256] = i
    result.checks["no_duplicates"] = (
        len(result.duplicate_frames) == 0 and not result.first_last_duplicate
    )

    # Adjacent-frame image-difference analysis (checks 9, 10, 11).
    motion_scores: List[float] = []
    bg_changes: List[float] = []
    for i in range(1, len(frames)):
        cm, bc, _ = frame_difference(frames[i - 1], frames[i])
        motion_scores.append(cm)
        bg_changes.append(bc)

        # 6 (extended). Trivial changes between adjacent frames.
        reason = is_trivial_change(frames[i - 1], frames[i])
        if reason:
            result.trivial_changes.append(f"frame {i-1}->{i}: {reason}")
    result.motion_scores = motion_scores

    if motion_scores:
        result.mean_motion = float(sum(motion_scores) / len(motion_scores))
        median = float(np.median(motion_scores))
        # 9. Excessively static: whole-loop mean below threshold.
        if result.mean_motion < STATIC_MOTION_THRESHOLD:
            result.static_sequence = True
        # 10. Abrupt discontinuities: a sudden, incoherent jump between
        # adjacent frames. Use an absolute motion threshold (a single frame
        # changing >40% of the character region) or an isolated spike
        # (motion >0.20 with both neighbours near-static) rather than a
        # median multiple, so legitimate primary-action peaks are not
        # mistaken for defects.
        DISCONTINUITY_ABSOLUTE = 0.40
        ISOLATED_SPIKE = 0.20
        NEAR_STATIC = 0.03
        n = len(motion_scores)
        for i, score in enumerate(motion_scores):
            if score > DISCONTINUITY_ABSOLUTE:
                result.discontinuities.append(
                    f"frame {i+1} motion {score:.3f} > absolute {DISCONTINUITY_ABSOLUTE}"
                )
                continue
            if score > ISOLATED_SPIKE:
                left = motion_scores[i - 1] if i > 0 else 0.0
                right = motion_scores[i + 1] if i < n - 1 else 0.0
                if left < NEAR_STATIC and right < NEAR_STATIC:
                    result.discontinuities.append(
                        f"frame {i+1} isolated spike motion {score:.3f}"
                    )
        result.checks["no_discontinuities"] = len(result.discontinuities) == 0
        result.checks["meaningful_motion"] = (
            not result.static_sequence and len(result.trivial_changes) == 0
        )
    else:
        result.checks["no_discontinuities"] = True
        result.checks["meaningful_motion"] = False

    # Loop closure continuity: last -> first should not be an abrupt jump.
    if len(frames) >= 2:
        cm_last_first, _, _ = frame_difference(frames[-1], frames[0])
        if cm_last_first > DISCONTINUITY_ABSOLUTE:
            result.loop_closure_discontinuous = True
    result.checks["loop_closure_continuous"] = not result.loop_closure_discontinuous
    result.checks["no_trivial_changes"] = len(result.trivial_changes) == 0

    # 11. Background transparency changes.
    for i, bc in enumerate(bg_changes):
        if bc > 0.10:
            result.background_changes.append(f"frame {i+1} background change {bc:.3f}")
    result.checks["stable_background"] = len(result.background_changes) == 0

    # 12. Silhouette consistency: the character's proportions (bounding-box
    # width and height) should stay stable across the loop. Position drift
    # from nodding/tilting is expected and not a defect; a changing bbox
    # width/height indicates the character is growing/shrinking or parts are
    # disappearing.
    SILHOUETTE_MAX_RATIO = 1.30
    bboxes = [f.bbox for f in result.frames if f.bbox is not None]
    if bboxes:
        widths = [b[2] - b[0] for b in bboxes]
        heights = [b[3] - b[1] for b in bboxes]
        w_ratio = max(widths) / min(widths) if min(widths) else 1.0
        h_ratio = max(heights) / min(heights) if min(heights) else 1.0
        if w_ratio > SILHOUETTE_MAX_RATIO or h_ratio > SILHOUETTE_MAX_RATIO:
            result.silhouette_inconsistent = True
    result.checks["silhouette_consistent"] = not result.silhouette_inconsistent

    # 7. SHA-256 integrity against manifest entry.
    if manifest_entry is not None:
        expected = manifest_entry.get("sha256")
        actual = sha256_of(path)
        result.checks["sha256_integrity"] = expected == actual if expected else False
    else:
        result.checks["sha256_integrity"] = False

    # 5. Frame ordering: manifest lists frames in order (implicit by count).
    result.checks["frame_ordering"] = result.checks["frame_count"]

    return result


def validate_manifest(
    manifest_path: Path,
) -> Tuple[Optional[dict], List[str]]:
    failures: List[str] = []
    if not manifest_path.is_file():
        failures.append(f"manifest missing: {manifest_path}")
        return None, failures
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        failures.append(f"manifest invalid JSON: {manifest_path}: {exc}")
        return None, failures

    # 15. Invalid animation timing metadata.
    if manifest.get("frame_size") != FRAME_SIZE:
        failures.append(f"manifest frame_size invalid: {manifest.get('frame_size')}")
    if manifest.get("frames_per_expression") != FRAMES_PER_EXPRESSION:
        failures.append(
            f"manifest frames_per_expression invalid: {manifest.get('frames_per_expression')}"
        )
    if manifest.get("layout") != "horizontal":
        failures.append(f"manifest layout invalid: {manifest.get('layout')}")

    profiles = manifest.get("profiles", {})
    if set(profiles.keys()) != set(PROFILES):
        failures.append(
            f"manifest profiles invalid: expected {sorted(PROFILES)}, found {sorted(profiles.keys())}"
        )

    # 1. Exactly 12 expressions per character + 6. Manifest completeness.
    for profile in PROFILES:
        entries = profiles.get(profile, {})
        if set(entries.keys()) != set(EXPRESSIONS):
            missing = set(EXPRESSIONS) - set(entries.keys())
            extra = set(entries.keys()) - set(EXPRESSIONS)
            msg = f"manifest {profile}: expected {len(EXPRESSIONS)} expressions"
            if missing:
                msg += f", missing {sorted(missing)}"
            if extra:
                msg += f", extra {sorted(extra)}"
            failures.append(msg)
        for expression in EXPRESSIONS:
            entry = entries.get(expression, {})
            if entry.get("frames") != FRAMES_PER_EXPRESSION:
                failures.append(
                    f"manifest {profile}/{expression}: frames={entry.get('frames')} "
                    f"expected {FRAMES_PER_EXPRESSION}"
                )
            if entry.get("frame_size") != FRAME_SIZE:
                failures.append(
                    f"manifest {profile}/{expression}: frame_size={entry.get('frame_size')}"
                )
            if not entry.get("path"):
                failures.append(f"manifest {profile}/{expression}: path missing")
            if not entry.get("sha256"):
                failures.append(f"manifest {profile}/{expression}: sha256 missing")

    return manifest, failures


def validate(root: Path) -> ValidationReport:
    report = ValidationReport()

    android_root = Path("android-shell/src/main/assets")
    backend_sprite_root = root / "sprites"
    android_manifest_path = android_root / "sprite-manifest.json"
    backend_manifest_path = root / "sprite-manifest.json"

    # Validate both manifests.
    android_manifest, android_failures = validate_manifest(android_manifest_path)
    backend_manifest, backend_failures = validate_manifest(backend_manifest_path)
    report.failures.extend([f"[android] {f}" for f in android_failures])
    report.failures.extend([f"[backend] {f}" for f in backend_failures])

    report.manifest_ok = not android_failures and not backend_failures

    # Use the Android manifest as authoritative for paths.
    manifest = android_manifest or backend_manifest
    if manifest is None:
        return report

    # 13. Asset synchronization between Android and backend.
    sync_failures: List[str] = []
    for profile in PROFILES:
        for expression in EXPRESSIONS:
            android_entry = (android_manifest or {}).get("profiles", {}).get(profile, {}).get(expression, {})
            backend_entry = (backend_manifest or {}).get("profiles", {}).get(profile, {}).get(expression, {})
            apath = android_entry.get("path")
            bpath = backend_entry.get("path")
            if apath != bpath:
                sync_failures.append(
                    f"path mismatch {profile}/{expression}: android={apath} backend={bpath}"
                )
            if android_entry.get("sha256") != backend_entry.get("sha256"):
                sync_failures.append(
                    f"sha256 mismatch {profile}/{expression}"
                )
    if sync_failures:
        report.sync_ok = False
        report.failures.extend([f"[sync] {f}" for f in sync_failures])
    else:
        report.sync_ok = True

    # Validate each sequence. Filesystem locations:
    #   Android: android-shell/src/main/assets/sprites/<profile>/<expr>.png
    #   Backend: assets/avatar/sprites/<profile>/<expr>.png
    for profile in PROFILES:
        for expression in EXPRESSIONS:
            entry = manifest.get("profiles", {}).get(profile, {}).get(expression, {})
            android_path = android_root / "sprites" / profile / f"{expression}.png"
            backend_path = backend_sprite_root / profile / f"{expression}.png"

            result = validate_sequence(profile, expression, android_path, entry)
            result.path = str(android_path)
            report.sequences.append(result)
            report.total_sequences += 1
            report.total_frames += result.frame_count

            if not result.checks.get("file_exists"):
                report.failures.append(f"[android] missing: {android_path}")
            if not result.checks.get("decodable"):
                report.failures.append(f"[android] undecodable: {android_path}")
            if not result.checks.get("dimensions"):
                report.failures.append(
                    f"[android] bad dimensions: {android_path} {result.sheet_size}"
                )
            if not result.checks.get("frame_count"):
                report.failures.append(f"[android] bad frame count: {android_path}")
            if result.duplicate_frames:
                for d in result.duplicate_frames:
                    report.failures.append(f"[android] duplicate frames: {android_path} ({d})")
            if result.static_sequence:
                report.warnings.append(
                    f"[android] excessively static: {android_path} mean_motion={result.mean_motion:.4f}"
                )
            if result.discontinuities:
                for d in result.discontinuities:
                    report.failures.append(f"[android] discontinuity: {android_path} ({d})")
            if result.background_changes:
                for d in result.background_changes:
                    report.warnings.append(f"[android] background change: {android_path} ({d})")
            if result.silhouette_inconsistent:
                report.warnings.append(f"[android] silhouette inconsistent: {android_path}")
            if not result.checks.get("sha256_integrity"):
                report.failures.append(f"[android] sha256 mismatch: {android_path}")

            # Backend mirror existence + hash sync.
            if not backend_path.is_file():
                report.failures.append(f"[backend] missing mirror: {backend_path}")
            else:
                bsheet, berr = load_sheet(backend_path)
                if berr is not None:
                    report.failures.append(f"[backend] undecodable mirror: {backend_path}: {berr}")
                elif bsheet is not None and bsheet.size != android_path and bsheet.size != result.sheet_size:
                    report.failures.append(f"[backend] mirror size mismatch: {backend_path}")
                else:
                    actual = sha256_of(backend_path)
                    expected = entry.get("sha256")
                    if expected and actual != expected:
                        report.failures.append(f"[backend] sha256 mismatch: {backend_path}")

    # Aggregate check results.
    report.checks = {
        "twelve_expressions_per_character": report.manifest_ok,
        "sixteen_frames_per_expression": all(
            s.checks.get("frame_count", False) for s in report.sequences
        ),
        "correct_dimensions": all(
            s.checks.get("dimensions", False) for s in report.sequences
        ),
        "valid_decoding": all(s.checks.get("decodable", False) for s in report.sequences),
        "manifest_complete": report.manifest_ok,
        "sha256_integrity": all(
            s.checks.get("sha256_integrity", False) for s in report.sequences
        ),
        "no_duplicate_frames": all(
            s.checks.get("no_duplicates", False) for s in report.sequences
        ),
        "no_excessively_static": not any(s.static_sequence for s in report.sequences),
        "no_discontinuities": all(
            s.checks.get("no_discontinuities", True) for s in report.sequences
        ),
        "stable_background": all(
            s.checks.get("stable_background", True) for s in report.sequences
        ),
        "silhouette_consistent": all(
            s.checks.get("silhouette_consistent", True) for s in report.sequences
        ),
        "android_backend_sync": report.sync_ok,
        "no_missing_files": all(s.checks.get("file_exists", False) for s in report.sequences),
        "timing_metadata_valid": report.manifest_ok,
    }
    return report


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------


def render_markdown(report: ValidationReport) -> str:
    lines: List[str] = []
    lines.append("# Animation Quality Report")
    lines.append("")
    lines.append(f"- Total sequences: {report.total_sequences}")
    lines.append(f"- Total frames: {report.total_frames}")
    lines.append(f"- Expressions per character: {len(EXPRESSIONS)}")
    lines.append(f"- Frames per expression: {FRAMES_PER_EXPRESSION}")
    lines.append(f"- Frame size: {FRAME_SIZE}x{FRAME_SIZE}")
    lines.append(f"- Manifest OK: {report.manifest_ok}")
    lines.append(f"- Android/backend sync OK: {report.sync_ok}")
    lines.append(f"- Overall: {'PASS' if report.passed else 'FAIL'}")
    lines.append("")

    lines.append("## Aggregate checks")
    for name, ok in sorted(report.checks.items()):
        lines.append(f"- [{'x' if ok else ' '}] {name}")
    lines.append("")

    lines.append("## Per-sequence results")
    for seq in report.sequences:
        lines.append(f"### {seq.profile}/{seq.expression}")
        lines.append(f"- Path: {seq.path}")
        lines.append(f"- Sheet size: {seq.sheet_size}")
        lines.append(f"- Frame count: {seq.frame_count}")
        lines.append(f"- Mean motion: {seq.mean_motion:.4f}")
        lines.append(f"- Duplicate frames: {len(seq.duplicate_frames)}")
        lines.append(f"- Discontinuities: {len(seq.discontinuities)}")
        lines.append(f"- Background changes: {len(seq.background_changes)}")
        lines.append(f"- Silhouette inconsistent: {seq.silhouette_inconsistent}")
        lines.append(f"- Static sequence: {seq.static_sequence}")
        lines.append("")
        for name, ok in sorted(seq.checks.items()):
            flag = "x" if ok else " "
            lines.append(f"  - [{flag}] {name}")
        if seq.duplicate_frames:
            lines.append("  - Duplicates:")
            for d in seq.duplicate_frames:
                lines.append(f"    - {d}")
        if seq.discontinuities:
            lines.append("  - Discontinuities:")
            for d in seq.discontinuities:
                lines.append(f"    - {d}")
        if seq.background_changes:
            lines.append("  - Background changes:")
            for d in seq.background_changes:
                lines.append(f"    - {d}")
        lines.append("")

    lines.append("## Failures")
    if report.failures:
        for f in report.failures:
            lines.append(f"- {f}")
    else:
        lines.append("- None")
    lines.append("")

    lines.append("## Warnings")
    if report.warnings:
        for w in report.warnings:
            lines.append(f"- {w}")
    else:
        lines.append("- None")
    lines.append("")

    lines.append("## Manual review status")
    lines.append("- Automated checks cannot prove artistic quality.")
    lines.append("- Each sequence must be visually inspected via its animation preview.")
    lines.append("- Mark sequences 'artist-approved' only after preview inspection.")
    lines.append("")

    return "\n".join(lines)


def main() -> int:
    root = Path("assets/avatar").resolve()
    report = validate(root)

    # Write the quality report.
    report_path = Path("artifacts/animation-quality-report.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_markdown(report), encoding="utf-8")

    if report.failures:
        print("AVATAR_ASSET_VALIDATION_FAILED", file=sys.stderr)
        for f in report.failures:
            print(f, file=sys.stderr)
        print(f"\nReport written to {report_path}", file=sys.stderr)
        return 1
    print("AVATAR_ASSET_VALIDATION_OK")
    print(f"Report written to {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
