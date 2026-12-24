"""Animation math: easing, interpolation, and 2D transforms used by the rig."""

from __future__ import annotations

import math
from typing import Callable, List, Tuple

# A keyframe is (frame_index, value). Values are interpolated linearly between
# adjacent keyframes; frames outside the first/last keyframe hold the boundary
# value so every sequence holds cleanly at its start and end (loop closure).

Keyframe = Tuple[int, float]


def ease_in_out_cubic(t: float) -> float:
    """Smooth ease-in/ease-out for natural-looking motion."""
    if t < 0.5:
        return 4.0 * t * t * t
    t = 1.0 - t
    return 1.0 - 4.0 * t * t * t


def ease_in_cubic(t: float) -> float:
    return t * t * t


def ease_out_cubic(t: float) -> float:
    t = 1.0 - t
    return 1.0 - t * t * t


def linear(t: float) -> float:
    return t


def clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def interpolate_keyframes(
    keyframes: List[Keyframe],
    frame: float,
    total: int,
    ease: Callable[[float], float] = ease_in_out_cubic,
) -> float:
    """Interpolate a single animated channel over `total` frames.

    Keyframes are expressed in a 0..(total-1) frame space and mapped to a
    normalized phase in [0, 1). The loop wraps so that frame `total` (the next
    loop's frame 0) returns to the frame-0 value, giving a seamless loop
    without requiring frame `total-1` to be pixel-identical to frame 0.

    Frame `total-1` is evaluated at phase `(total-1)/total`, so it is
    partway back to the start rather than identical to it. The final step from
    frame `total-1` back to frame 0 is the remaining `1/total` of the cycle,
    which is small and smooth.
    """
    if not keyframes:
        return 0.0
    if len(keyframes) == 1:
        return keyframes[0][1]

    # Normalize keyframes into normalized phase [0, 1).
    kf = sorted(keyframes, key=lambda k: k[0])
    first_frame = kf[0][0]
    # Loop period is the full frame count: frame `total` == frame 0 of next loop.
    period = float(total)

    # Position within the cycle [0, 1).
    t_cycle = ((frame - first_frame) % period) / period

    # Clamp to available keyframe range for extrapolation safety.
    if t_cycle <= 0.0:
        return kf[0][1]
    if t_cycle >= 1.0:
        return kf[-1][1]

    # Find the enclosing segment, comparing against normalized keyframe phases.
    for i in range(len(kf) - 1):
        f0, v0 = kf[i]
        f1, v1 = kf[i + 1]
        p0 = (f0 - first_frame) / period
        p1 = (f1 - first_frame) / period
        seg_span = p1 - p0
        if seg_span <= 0:
            continue
        if p0 <= t_cycle <= p1:
            local = (t_cycle - p0) / seg_span
            return v0 + (v1 - v0) * ease(clip(local, 0.0, 1.0))

    return kf[-1][1]


def rotate_point(x: float, y: float, cx: float, cy: float, angle: float) -> Tuple[float, float]:
    """Rotate point (x, y) around center (cx, cy) by `angle` radians."""
    s = math.sin(angle)
    c = math.cos(angle)
    nx = x - cx
    ny = y - cy
    return cx + c * nx - s * ny, cy + s * nx + c * ny


def bilinear_sample(img, x: float, y: float):
    """Sample an RGBA PIL image at fractional (x, y) with bilinear filtering."""
    from PIL import Image

    w, h = img.size
    x0 = int(math.floor(x))
    y0 = int(math.floor(y))
    x1 = x0 + 1
    y1 = y0 + 1
    dx = x - x0
    dy = y - y0

    def get(px: int, py: int):
        px = clip(px, 0, w - 1)
        py = clip(py, 0, h - 1)
        return img.getpixel((px, py))

    p00 = get(x0, y0)
    p10 = get(x1, y0)
    p01 = get(x0, y1)
    p11 = get(x1, y1)
    out = []
    for i in range(4):
        v = (
            p00[i] * (1 - dx) * (1 - dy)
            + p10[i] * dx * (1 - dy)
            + p01[i] * (1 - dx) * dy
            + p11[i] * dx * dy
        )
        out.append(int(round(v)))
    return tuple(out)
