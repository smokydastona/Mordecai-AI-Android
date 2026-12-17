"""Layer extraction, erasure, and compositing for component-rigged avatars."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import math

from PIL import Image, ImageDraw

from .math import clip, rotate_point


@dataclass
class Feature:
    """One animatable facial/body component extracted from a source portrait."""

    name: str
    # Source bounding box [x0, y0, x1, y1] in the source portrait.
    bbox: Tuple[int, int, int, int]
    # Center of rotation/translation in source coords.
    anchor: Tuple[float, float]
    # Fill color used to erase this feature from the base layer (RGBA).
    fill: Tuple[int, int, int, int] = (0, 0, 0, 0)


def extract_layer(source: Image.Image, feature: Feature) -> Image.Image:
    """Crop a feature's bounding box as an RGBA layer on a transparent canvas."""
    x0, y0, x1, y1 = feature.bbox
    return source.crop((x0, y0, x1, y1)).convert("RGBA")


def erase_region(image: Image.Image, feature: Feature) -> Image.Image:
    """Paint a feature's bounding box out of `image` with its fill color.

    Returns a new image; the original is not mutated.
    """
    out = image.copy()
    x0, y0, x1, y1 = feature.bbox
    draw = ImageDraw.Draw(out, "RGBA")
    draw.rectangle([x0, y0, x1, y1], fill=feature.fill)
    return out


def stretch_layer(layer: Image.Image, sx: float, sy: float) -> Image.Image:
    """Return a copy of `layer` stretched non-uniformly around its center.

    Stretching around the center keeps the feature anchored to its natural
    position so subsequent translation lands on the right spot.
    """
    if abs(sx - 1.0) < 0.001 and abs(sy - 1.0) < 0.001:
        return layer
    lw, lh = layer.size
    nw = max(1, int(round(lw * sx)))
    nh = max(1, int(round(lh * sy)))
    stretched = layer.resize((nw, nh), Image.Resampling.NEAREST)
    # Recenter the stretched content on a canvas matching the original size so
    # the anchor math stays valid.
    canvas = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    ox = (lw - nw) // 2
    oy = (lh - nh) // 2
    canvas.paste(stretched, (ox, oy), stretched)
    return canvas


def place_layer(
    base: Image.Image,
    layer: Image.Image,
    feature_origin: Tuple[int, int],
    dx: float,
    dy: float,
    sx: float = 1.0,
    sy: float = 1.0,
    angle: float = 0.0,
    anchor: Tuple[float, float] = (0.5, 0.5),
) -> Image.Image:
    """Composite `layer` onto `base` with exact affine control.

    The layer's natural origin (its bbox origin in source space) is at
    `feature_origin` in base space. The layer is then scaled non-uniformly
    around `anchor` (fraction of layer size), rotated around `anchor` by
    `angle` radians, and translated by `(dx, dy)`.

    Mapping (base-space output q) -> (layer-space input p):
        q = P0 + R * S * (p - A) + A + T
    where P0 = feature_origin, A = anchor in layer coords,
          S = diag(sx, sy), R = rotation(angle), T = (dx, dy).
    Inverted to sample the layer for each base pixel.
    """
    out = base.copy()
    lw, lh = layer.size
    if lw == 0 or lh == 0:
        return out

    p0x, p0y = feature_origin
    ax, ay = anchor[0] * lw, anchor[1] * lh

    c = math.cos(angle)
    s = math.sin(angle)

    # Inverse linear part: (R*S)^-1 = S^-1 * R^-1
    a = c / sx if sx else 1.0
    b = s / sy if sy else 0.0
    d = -s / sx if sx else 0.0
    e = c / sy if sy else 1.0

    sx_pt = p0x + ax + dx
    sy_pt = p0y + ay + dy

    # Translation term: A - (R*S)^-1 * (P0 + A + T)
    tc = ax - (a * sx_pt + b * sy_pt)
    tf = ay - (d * sx_pt + e * sy_pt)

    canvas = Image.new("RGBA", base.size, (0, 0, 0, 0))
    canvas = layer.transform(
        base.size,
        Image.AFFINE,
        (a, b, tc, d, e, tf),
        resample=Image.BICUBIC,
        fillcolor=(0, 0, 0, 0),
    )
    out.alpha_composite(canvas)
    return out


def composite_frame(
    base: Image.Image,
    layers: dict,
    feature_transforms: dict,
    size: Tuple[int, int] = (256, 256),
) -> Image.Image:
    """Assemble one frame at source resolution, then downsample to `size`."""
    out = base.copy()
    for name, layer in layers.items():
        t = feature_transforms.get(name, {})
        out = place_layer(
            out,
            layer,
            t.get("origin", (0, 0)),
            t.get("dx", 0.0),
            t.get("dy", 0.0),
            sx=t.get("scale_x", 1.0),
            sy=t.get("scale_y", 1.0),
            angle=t.get("angle", 0.0),
            anchor=t.get("anchor", (0.5, 0.5)),
        )

    out = out.convert("RGBA")
    out = out.resize(size, Image.Resampling.NEAREST)
    return out
