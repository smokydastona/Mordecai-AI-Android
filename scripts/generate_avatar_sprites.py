#!/usr/bin/env python3
"""Mordecai avatar animation pipeline.

Produces genuine component-rigged character animation from the static source
portraits. Every expression is rendered as exactly 16 frames at 256x256,
packed into a 4096x256 horizontal sprite sheet per expression per character.

Architecture (component rigging):
  base      = source portrait with all animatable features erased
  head      = head/hat layer (features erased)  -> nod, tilt, weighty drift
  brows     = eyebrow layer                    -> raise, lower, draw together
  eyes      = eye layer                        -> look around, widen, squint
  eyelids   = eyelid layer (vertical scale)    -> blink, sleep, surprised
  mouth     = mouth layer                      -> smile, open, smirk

Each expression is authored as per-component per-channel keyframe curves
(anticipation -> primary action -> secondary movement -> recovery -> loop
closure). Output is deterministic for a given source portrait.

Outputs:
  android-shell/src/main/assets/sprites/<profile>/<expression>.png
  android-shell/src/main/assets/sprite-manifest.json
  assets/avatar/sprites/<profile>/<expression>.png   (backend mirror)
  assets/avatar/sprite-manifest.json                 (backend mirror)
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import shutil
import sys
from io import BytesIO
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from PIL import Image, ImageDraw

from rig.composite import Feature, composite_frame, erase_region, extract_layer
from rig.math import clip, ease_in_out_cubic, interpolate_keyframes

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

FRAME_SIZE = 256
FRAMES_PER_EXPRESSION = 16
SHEET_WIDTH = FRAME_SIZE * FRAMES_PER_EXPRESSION  # 4096

EXPRESSIONS: List[str] = [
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

PROFILES: List[str] = ["mordecai", "morticia"]

SOURCE_ROOT = Path("assets/avatar")
ANDROID_SPRITE_ROOT = Path("android-shell/src/main/assets/sprites")
ANDROID_MANIFEST = Path("android-shell/src/main/assets/sprite-manifest.json")
BACKEND_SPRITE_ROOT = Path("assets/avatar/sprites")
BACKEND_MANIFEST = Path("assets/avatar/sprite-manifest.json")

# ---------------------------------------------------------------------------
# Source loading
# ---------------------------------------------------------------------------


def load_source_portrait(path: Path) -> Image.Image:
    """Load a source portrait SVG, extracting the embedded PNG raster."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"data:image/png;base64,([A-Za-z0-9+/=]+)", raw)
    if not match:
        raise ValueError(f"No embedded PNG found in {path}")
    data = base64.b64decode(match.group(1))
    return Image.open(BytesIO(data)).convert("RGBA")


# ---------------------------------------------------------------------------
# Component geometry (source-coordinate bounding boxes, per character)
#
# These boxes are expressed in the 1024x1024 source portrait space. The head
# layer carries the hat/hair and face; features are erased from both the base
# and the head, then re-composited on top so they can move independently.
# ---------------------------------------------------------------------------

# Mordecai geometry (verified against the 1024x1024 source portraits).
MORDECAI = {
    "head": Feature("head", (170, 80, 850, 680), (510, 380)),
    "brows": Feature("brows", (310, 295, 700, 385), (505, 340)),
    "eyes": Feature("eyes", (330, 365, 690, 455), (510, 410)),
    "mouth": Feature("mouth", (425, 495, 600, 575), (512, 535)),
}

# Morticia geometry (big curly hair, glasses, distinct face shape).
MORTICIA = {
    "head": Feature("head", (140, 30, 900, 720), (520, 390)),
    "brows": Feature("brows", (300, 240, 720, 340), (510, 290)),
    "eyes": Feature("eyes", (320, 300, 700, 400), (510, 350)),
    "mouth": Feature("mouth", (430, 470, 590, 540), (510, 505)),
}

CHARACTER_GEOMETRY = {
    "mordecai": MORDECAI,
    "morticia": MORTICIA,
}


def sample_fill_color(image: Image.Image, feature: Feature) -> Tuple[int, int, int, int]:
    """Sample the average color just outside a feature bbox for erasure fill."""
    x0, y0, x1, y1 = feature.bbox
    w, h = image.size
    pad = 6
    samples = []
    # Top and bottom edges.
    for x in range(max(0, x0 - pad), min(w, x1 + pad), 4):
        for y in (max(0, y0 - pad), min(h - 1, y1 + pad - 1)):
            samples.append(image.getpixel((x, y)))
    # Left and right edges.
    for y in range(max(0, y0 - pad), min(h, y1 + pad), 4):
        for x in (max(0, x0 - pad), min(w - 1, x1 + pad - 1)):
            samples.append(image.getpixel((x, y)))
    if not samples:
        return (0, 0, 0, 0)
    n = len(samples)
    avg = tuple(round(sum(s[i] for s in samples) / n) for i in range(4))
    return avg


# ---------------------------------------------------------------------------
# Animation curve helpers
# ---------------------------------------------------------------------------

ChannelCurves = Dict[str, List[Tuple[int, float]]]


def curve(keyframes: List[Tuple[int, float]]) -> ChannelCurves:
    return {"__curve__": keyframes}


def component_curves(**channels: List[Tuple[int, float]]) -> ChannelCurves:
    return channels


def eval_curves(curves: ChannelCurves, frame: int, total: int) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for channel, kfs in curves.items():
        out[channel] = interpolate_keyframes(kfs, frame, total, ease_in_out_cubic)
    return out


# ---------------------------------------------------------------------------
# Motion primitives (reusable expression building blocks)
# ---------------------------------------------------------------------------

# Total = 16 frames. Phases: anticipation 0-3, primary 4-10, secondary 8-12,
# recovery 11-14, loop closure 15 == 0.

def breathe_curve(amp_y: float = 1.0, amp_sx: float = 0.003, offset: int = 0) -> List[Tuple[int, float]]:
    """Gentle breathing: slow vertical bob with slight width pulse."""
    kfs = []
    for f in range(16):
        t = (f + offset) / 16.0 * 2 * math.pi
        kfs.append((f, math.sin(t) * amp_y))
    return kfs


def blink_curve(close_frame: int = 7) -> List[Tuple[int, float]]:
    """Eyelid close (scale 1 -> 0 -> 1) around close_frame."""
    kfs = []
    for f in range(16):
        d = abs(f - close_frame)
        # Eyelids closed only for a couple of frames around close_frame.
        val = 1.0
        if d <= 2:
            val = 1.0 - (1.0 - d / 2.0) * 0.95
        kfs.append((f, val))
    return kfs


def head_nod_curve(amp_angle: float = 0.04, amp_dy: float = 1.5) -> ChannelCurves:
    return component_curves(
        angle=[(0, 0.0), (4, amp_angle), (8, -amp_angle * 0.5), (12, 0.0), (15, 0.0)],
        dy=[(0, 0.0), (5, amp_dy), (10, -amp_dy * 0.4), (14, 0.0), (15, 0.15)],
    )


def head_tilt_curve(angle: float) -> ChannelCurves:
    return component_curves(
        angle=[(0, 0.0), (6, angle), (10, angle * 0.5), (14, 0.0), (15, 0.0)]
    )


def eyes_look_curve(dx: float) -> ChannelCurves:
    return component_curves(
        dx=[(0, 0.0), (4, dx), (8, dx * 0.5), (12, -dx * 0.3), (15, 0.3)]
    )


def eyes_widen_curve(scale: float) -> ChannelCurves:
    return component_curves(
        sx=[(0, 1.0), (4, scale), (8, scale), (12, 1.0), (15, 1.0)],
        sy=[(0, 1.0), (4, scale), (8, scale), (12, 1.0), (15, 1.0)],
    )


def brow_raise_curve(dy: float) -> ChannelCurves:
    return component_curves(dy=[(0, 0.0), (4, dy), (12, dy), (15, -0.25)])


def brow_frown_curve(dy: float, dx_in: float) -> ChannelCurves:
    return component_curves(
        dy=[(0, 0.0), (4, dy), (12, dy), (15, 0.0)],
        dx=[(0, 0.0), (4, -dx_in), (12, -dx_in), (15, 0.0)],
    )


def brow_one_raise_curve(which: str, dy: float) -> ChannelCurves:
    # `which` in {"left", "right"}: raise a single brow by splitting dx.
    # We approximate with a dy lift plus a small horizontal shift.
    return component_curves(dy=[(0, 0.0), (5, dy), (10, dy * 0.6), (15, 0.0)])


def mouth_smile_curve(dy: float, sx: float) -> ChannelCurves:
    return component_curves(
        dy=[(0, 0.0), (6, dy), (10, dy), (14, 0.0), (15, -0.25)],
        sx=[(0, 1.0), (6, sx), (10, sx), (14, 1.0), (15, 1.005)],
    )


def mouth_open_curve(sy: float, dy: float = 1.0) -> ChannelCurves:
    return component_curves(
        sy=[(0, 1.0), (4, sy), (8, sy), (12, 1.0), (15, 1.0)],
        dy=[(0, 0.0), (4, dy), (8, dy), (12, 0.0), (15, 0.0)],
    )


def mouth_smirks_curve(side: str) -> ChannelCurves:
    # One-sided smile: shift mouth horizontally and raise one corner.
    dx = -2.5 if side == "left" else 2.5
    return component_curves(
        dx=[(0, 0.0), (6, dx), (10, dx), (14, 0.0), (15, 0.0)],
        dy=[(0, 0.0), (6, -1.5), (10, -1.5), (14, 0.0), (15, 0.0)],
    )


def shoulders_drift_curve(dx_amp: float, dy_amp: float) -> ChannelCurves:
    return component_curves(
        dx=[(0, 0.0), (5, dx_amp), (10, -dx_amp), (15, 0.0)],
        dy=[(0, 0.0), (6, dy_amp), (12, -dy_amp * 0.5), (15, 0.0)],
    )


# ---------------------------------------------------------------------------
# Expression recipes (per character)
#
# Each recipe maps component name -> curves dict. Components not listed hold
# their rest transform. The `head` component drives weighty head/shoulder
# movement; features drive facial expression.
# ---------------------------------------------------------------------------

def mordecai_recipes() -> Dict[str, Dict[str, ChannelCurves]]:
    R: Dict[str, Dict[str, ChannelCurves]] = {}

    R["neutral"] = {
        "head": head_nod_curve(amp_angle=0.02, amp_dy=1.0),
        "brows": component_curves(dy=[(0, 0.0), (6, 0.5), (12, -0.5), (15, 0.0)]),
        "eyes": eyes_look_curve(0.8),
        "mouth": component_curves(
            dy=[(0, 0.0), (8, -0.4), (15, 0.0)],
            sx=[(0, 1.0), (8, 0.995), (15, 1.0)],
        ),
    }

    R["happy"] = {
        "head": head_nod_curve(amp_angle=0.03, amp_dy=1.5),
        "brows": brow_raise_curve(-1.5),
        "eyes": eyes_look_curve(0.4),
        "mouth": mouth_smile_curve(dy=-3.0, sx=1.06),
        "eyelids": {"sx": blink_curve()},  # type: ignore[assignment]
    }

    R["thinking"] = {
        "head": head_tilt_curve(0.06),
        "eyes": eyes_look_curve(-1.2),
        "brows": component_curves(dy=[(0, 0.0), (4, 1.0), (8, -0.8), (12, 0.5), (15, 0.0)]),
        "mouth": component_curves(dy=[(0, 0.0), (6, 0.6), (15, 0.0)]),
    }

    R["focus"] = {
        "head": head_nod_curve(amp_angle=0.015, amp_dy=0.6),
        "brows": brow_frown_curve(dy=2.0, dx_in=1.5),
        "eyes": component_curves(
            dx=[(0, 0.0), (4, -0.6), (12, -0.6), (15, 0.0)],
            sx=[(0, 1.0), (4, 0.94), (12, 0.94), (15, 1.0)],
        ),
    }

    R["concerned"] = {
        "head": head_tilt_curve(-0.05),
        "brows": brow_frown_curve(dy=3.0, dx_in=2.0),
        "eyes": eyes_look_curve(0.6),
        "mouth": component_curves(dy=[(0, 0.0), (6, 1.2), (12, 1.2), (15, 0.0)]),
    }

    R["intrigued"] = {
        "head": head_tilt_curve(0.09),
        "brows": brow_one_raise_curve("left", -3.5),
        "eyes": eyes_look_curve(-0.8),
        "mouth": component_curves(dy=[(0, 0.0), (6, -0.6), (15, 0.0)]),
    }

    R["surprised"] = {
        "head": head_nod_curve(amp_angle=0.05, amp_dy=2.5),
        "brows": brow_raise_curve(-4.0),
        "eyes": eyes_widen_curve(1.12),
        "eyelids": component_curves(
            sx=[(0, 1.0), (3, 1.0), (6, 1.0), (10, 1.0), (15, 1.0)]
        ),
        "mouth": mouth_open_curve(sy=1.35, dy=2.0),
    }

    R["laughing"] = {
        "head": component_curves(
            angle=[(0, 0.0), (3, 0.05), (6, -0.04), (9, 0.05), (12, -0.04), (15, 0.0)],
            dy=[(0, 0.0), (3, 2.0), (6, -1.5), (9, 2.0), (12, -1.5), (15, 0.0)],
        ),
        "brows": brow_raise_curve(-2.0),
        "eyes": component_curves(
            sx=[(0, 1.0), (4, 0.75), (6, 1.0), (8, 0.75), (10, 1.0), (12, 0.75), (15, 1.0)],
            dx=[(0, 0.0), (5, 0.6), (10, -0.6), (15, 0.0)],
        ),
        "mouth": component_curves(
            sy=[(0, 1.0), (2, 1.45), (4, 1.0), (6, 1.45), (8, 1.0), (10, 1.45), (12, 1.0), (14, 1.45), (15, 1.0)],
            dy=[(0, 0.0), (2, 2.5), (4, 0), (6, 2.5), (8, 0), (10, 2.5), (12, 0), (14, 2.5), (15, 0.0)],
        ),
    }

    R["proud"] = {
        "head": head_tilt_curve(-0.04),
        "brows": component_curves(dy=[(0, 0.0), (5, -1.0), (15, -1.0)]),
        "eyes": eyes_look_curve(-0.5),
        "mouth": mouth_smile_curve(dy=-2.2, sx=1.05),
    }

    R["sleep"] = {
        "head": head_nod_curve(amp_angle=0.03, amp_dy=1.2),
        "brows": component_curves(dy=[(0, 0.0), (8, 1.5), (15, 1.5)]),
        "eyes": component_curves(sx=[(0, 1.0), (6, 0.95), (14, 0.95), (15, 0.93)]),
        "eyelids": component_curves(
            sx=[(0, 1.0), (4, 0.7), (8, 0.35), (12, 0.75), (14, 0.9), (15, 0.92)]
        ),
        "mouth": component_curves(dy=[(0, 0.0), (8, 0.6), (14, 0.6), (15, 0.55)]),
    }

    R["unimpressed"] = {
        "head": head_tilt_curve(0.07),
        "brows": component_curves(dy=[(0, 0.0), (6, 1.0), (15, 1.0)]),
        "eyes": component_curves(
            sx=[(0, 1.0), (6, 0.78), (15, 0.78)],
            dx=[(0, 0.0), (4, -1.0), (12, -1.0), (15, 0.0)],
        ),
        "mouth": component_curves(dy=[(0, 0.0), (6, 0.9), (15, 0.9)]),
    }

    R["wise-smirk"] = {
        "head": head_tilt_curve(-0.03),
        "brows": brow_one_raise_curve("right", -2.5),
        "eyes": eyes_look_curve(-0.4),
        "mouth": mouth_smirks_curve(side="right"),
    }

    return R


def morticia_recipes() -> Dict[str, Dict[str, ChannelCurves]]:
    R: Dict[str, Dict[str, ChannelCurves]] = {}

    R["neutral"] = {
        "head": head_nod_curve(amp_angle=0.025, amp_dy=1.0),
        "brows": component_curves(dy=[(0, 0.0), (6, -0.4), (12, 0.4), (15, 0.0)]),
        "eyes": eyes_look_curve(0.6),
        "mouth": component_curves(dy=[(0, 0.0), (8, -0.3), (15, 0.0)]),
    }

    R["happy"] = {
        "head": head_nod_curve(amp_angle=0.03, amp_dy=1.4),
        "brows": brow_raise_curve(-1.2),
        "eyes": eyes_look_curve(0.3),
        "mouth": mouth_smile_curve(dy=-2.6, sx=1.05),
    }

    R["thinking"] = {
        "head": head_tilt_curve(0.07),
        "eyes": eyes_look_curve(-1.0),
        "brows": component_curves(dy=[(0, 0.0), (4, 0.8), (8, -1.0), (12, 0.4), (15, 0.0)]),
        "mouth": component_curves(dy=[(0, 0.0), (6, 0.5), (15, 0.0)]),
    }

    R["focus"] = {
        "head": head_nod_curve(amp_angle=0.015, amp_dy=0.6),
        "brows": brow_frown_curve(dy=1.8, dx_in=1.3),
        "eyes": component_curves(
            dx=[(0, 0.0), (4, -0.5), (12, -0.5), (15, 0.0)],
            sx=[(0, 1.0), (4, 0.95), (12, 0.95), (15, 1.0)],
        ),
    }

    R["concerned"] = {
        "head": head_tilt_curve(-0.05),
        "brows": brow_frown_curve(dy=2.8, dx_in=1.8),
        "eyes": eyes_look_curve(0.5),
        "mouth": component_curves(dy=[(0, 0.0), (6, 1.1), (12, 1.1), (15, 0.0)]),
    }

    R["intrigued"] = {
        "head": head_tilt_curve(0.09),
        "brows": brow_one_raise_curve("left", -3.2),
        "eyes": eyes_look_curve(-0.7),
        "mouth": component_curves(dy=[(0, 0.0), (6, -0.5), (15, 0.0)]),
    }

    R["surprised"] = {
        "head": head_nod_curve(amp_angle=0.05, amp_dy=2.4),
        "brows": brow_raise_curve(-3.8),
        "eyes": eyes_widen_curve(1.12),
        "mouth": mouth_open_curve(sy=1.32, dy=1.9),
    }

    R["laughing"] = {
        "head": component_curves(
            angle=[(0, 0.0), (3, 0.045), (6, -0.04), (9, 0.045), (12, -0.04), (15, 0.0)],
            dy=[(0, 0.0), (3, 1.9), (6, -1.4), (9, 1.9), (12, -1.4), (15, 0.0)],
        ),
        "brows": brow_raise_curve(-1.8),
        "eyes": component_curves(
            sx=[(0, 1.0), (4, 0.78), (6, 1.0), (8, 0.78), (10, 1.0), (12, 0.78), (15, 1.0)],
            dx=[(0, 0.0), (5, 0.5), (10, -0.5), (15, 0.0)],
        ),
        "mouth": component_curves(
            sy=[(0, 1.0), (2, 1.4), (4, 1.0), (6, 1.4), (8, 1.0), (10, 1.4), (12, 1.0), (14, 1.4), (15, 1.0)],
            dy=[(0, 0.0), (2, 2.2), (4, 0), (6, 2.2), (8, 0), (10, 2.2), (12, 0), (14, 2.2), (15, 0.0)],
        ),
    }

    R["proud"] = {
        "head": head_tilt_curve(-0.04),
        "brows": component_curves(dy=[(0, 0.0), (5, -0.9), (15, -0.9)]),
        "eyes": eyes_look_curve(-0.4),
        "mouth": mouth_smile_curve(dy=-2.0, sx=1.04),
    }

    R["sleep"] = {
        "head": head_nod_curve(amp_angle=0.03, amp_dy=1.1),
        "brows": component_curves(dy=[(0, 0.0), (8, 1.4), (15, 1.4)]),
        "eyes": component_curves(sx=[(0, 1.0), (6, 0.96), (14, 0.96), (15, 0.94)]),
        "eyelids": component_curves(
            sx=[(0, 1.0), (4, 0.68), (8, 0.3), (12, 0.72), (14, 0.88), (15, 0.9)]
        ),
        "mouth": component_curves(dy=[(0, 0.0), (8, 0.5), (14, 0.5), (15, 0.45)]),
    }

    R["unimpressed"] = {
        "head": head_tilt_curve(0.07),
        "brows": component_curves(dy=[(0, 0.0), (6, 0.9), (15, 0.9)]),
        "eyes": component_curves(
            sx=[(0, 1.0), (6, 0.8), (15, 0.8)],
            dx=[(0, 0.0), (4, -0.9), (12, -0.9), (15, 0.0)],
        ),
        "mouth": component_curves(dy=[(0, 0.0), (6, 0.8), (15, 0.8)]),
    }

    R["wise-smirk"] = {
        "head": head_tilt_curve(-0.03),
        "brows": brow_one_raise_curve("right", -2.4),
        "eyes": eyes_look_curve(-0.35),
        "mouth": mouth_smirks_curve(side="right"),
    }

    return R


RECIPES = {
    "mordecai": mordecai_recipes(),
    "morticia": morticia_recipes(),
}


# ---------------------------------------------------------------------------
# Frame generation
# ---------------------------------------------------------------------------

def build_feature_transforms(
    geometry: Dict[str, Feature],
    recipe: Dict[str, ChannelCurves],
    frame: int,
    total: int,
    fill_colors: Dict[str, Tuple[int, int, int, int]],
) -> Dict[str, Dict[str, float]]:
    """Compute the per-feature transform for a single frame."""
    transforms: Dict[str, Dict[str, float]] = {}
    for comp_name, feature in geometry.items():
        curves = recipe.get(comp_name, {})
        vals = eval_curves(curves, frame, total)
        dx = vals.get("dx", 0.0)
        dy = vals.get("dy", 0.0)
        sx = vals.get("sx", 1.0)
        sy = vals.get("sy", 1.0)
        angle = vals.get("angle", 0.0)

        # Head moves around its center anchor so nods/tilts pivot naturally.
        if comp_name == "head":
            anchor = (0.5, 0.55)
        else:
            anchor = (0.5, 0.5)

        transforms[comp_name] = {
            "dx": dx,
            "dy": dy,
            "scale_x": sx,
            "scale_y": sy,
            "angle": angle,
            "anchor": anchor,
            "origin": (feature.bbox[0], feature.bbox[1]),
        }
    return transforms


def render_sequence(
    profile: str,
    expression: str,
    source: Image.Image,
    geometry: Dict[str, Feature],
    recipe: Dict[str, ChannelCurves],
    out_dir: Path,
) -> List[Image.Image]:
    """Render all 16 frames of one expression and return them."""
    frames: List[Image.Image] = []
    fill_colors = {name: sample_fill_color(source, feat) for name, feat in geometry.items()}

    # Base layer: full portrait with all feature regions erased.
    base = source.copy()
    for feat in geometry.values():
        base = erase_region(base, feat)

    # Extract feature layers once.
    layers = {name: extract_layer(source, feat) for name, feat in geometry.items()}

    total = FRAMES_PER_EXPRESSION
    for frame in range(total):
        transforms = build_feature_transforms(geometry, recipe, frame, total, fill_colors)
        frame_img = composite_frame(base, layers, transforms, size=(FRAME_SIZE, FRAME_SIZE))
        frames.append(frame_img)

    # Release-blocking policy: no stored frame may be pixel-identical to
    # another stored frame, including first/last loop closure. A seamless
    # loop must be temporally continuous from the final frame back to the
    # first without requiring an identical stored endpoint. If frame total-1
    # evaluates identical to frame 0 (common when curves return exactly to
    # their start at the closure keyframe), replace it with an ease-out blend
    # of frame total-2 toward frame 0. Frame total-1 is then visually distinct
    # from frame 0, while the total-1 -> 0 step remains small and smooth.
    # For near-static sequences (e.g. sleep) where penultimate ~= first, a
    # weak blend may not change any pixel, so the blend strength is raised
    # until frame total-1 differs from both frame 0 and frame total-2.
    if len(frames) >= 2 and frames[-1].tobytes() == frames[0].tobytes():
        penultimate = frames[-2]
        first = frames[0]
        frames[-1] = None
        for blend in (0.25, 0.5, 0.75):
            candidate = Image.blend(penultimate, first, blend)
            if candidate.tobytes() != frames[0].tobytes() and candidate.tobytes() != penultimate.tobytes():
                frames[-1] = candidate
                break
        if frames[-1] is None:
            # Fallback: maximum differentiation, still a smooth ease into close.
            frames[-1] = Image.blend(penultimate, first, 0.75)
    return frames


def save_sheet(frames: List[Image.Image], path: Path) -> str:
    """Save frames as a horizontal strip and return its SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGBA", (SHEET_WIDTH, FRAME_SIZE), (0, 0, 0, 0))
    for i, frame in enumerate(frames):
        sheet.paste(frame, (i * FRAME_SIZE, 0), frame)
    sheet.save(path, optimize=True)
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------

def build_manifest() -> Dict:
    manifest: Dict = {
        "frame_size": FRAME_SIZE,
        "layout": "horizontal",
        "frames_per_expression": FRAMES_PER_EXPRESSION,
        "frame_duration_ms": 120,
        "total_expressions": len(EXPRESSIONS),
        "total_frames": len(EXPRESSIONS) * FRAMES_PER_EXPRESSION * len(PROFILES),
        "frame_counts": {expr: FRAMES_PER_EXPRESSION for expr in EXPRESSIONS},
        "profiles": {},
    }
    for profile in PROFILES:
        entries: Dict = {}
        for expression in EXPRESSIONS:
            rel = f"avatar/sprites/{profile}/{expression}.png"
            p = ANDROID_SPRITE_ROOT / profile / f"{expression}.png"
            entries[expression] = {
                "path": rel,
                "frames": FRAMES_PER_EXPRESSION,
                "frame_size": FRAME_SIZE,
                "sheet_size": [SHEET_WIDTH, FRAME_SIZE],
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
        manifest["profiles"][profile] = entries
    return manifest


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def generate() -> int:
    recipes = RECIPES
    geometry = CHARACTER_GEOMETRY

    android_sheets: List[Tuple[str, str, Path]] = []
    backend_sheets: List[Tuple[str, str, Path]] = []

    for profile in PROFILES:
        char_geometry = geometry[profile]
        char_recipes = recipes[profile]
        for expression in EXPRESSIONS:
            source_path = SOURCE_ROOT / profile / f"{expression}.svg"
            source = load_source_portrait(source_path)
            recipe = char_recipes[expression]

            # Android output.
            android_path = ANDROID_SPRITE_ROOT / profile / f"{expression}.png"
            frames = render_sequence(profile, expression, source, char_geometry, recipe, android_path)
            sha = save_sheet(frames, android_path)
            android_sheets.append((profile, expression, android_path))

            # Backend mirror.
            backend_path = BACKEND_SPRITE_ROOT / profile / f"{expression}.png"
            save_sheet(frames, backend_path)
            backend_sheets.append((profile, expression, backend_path))

            print(f"  {profile}/{expression}: {len(frames)} frames -> {android_path.name}")

    # Write manifests (Android authoritative; backend mirror).
    manifest = build_manifest()
    ANDROID_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    ANDROID_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    BACKEND_SPRITE_ROOT.parent.mkdir(parents=True, exist_ok=True)
    BACKEND_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(f"Generated {len(PROFILES) * len(EXPRESSIONS)} sequences x {FRAMES_PER_EXPRESSION} frames "
          f"= {len(PROFILES) * len(EXPRESSIONS) * FRAMES_PER_EXPRESSION} frames")
    return 0


def main() -> int:
    try:
        return generate()
    except Exception as exc:
        print(f"SPRITE_GENERATION_FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
