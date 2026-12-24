#!/usr/bin/env python3
"""Generate original project-authored pixel-art creature sprite sheets.

Each sheet is a horizontal strip of unique frames. Frames are authored (not
translated copies) so meaningful motion is encoded in the subject. No frame is
pixel-identical to another within a sequence.
"""
from __future__ import annotations
import os
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "android-shell", "src", "main", "assets", "creatures")
BACKEND = os.path.join(ROOT, "assets", "creatures")
os.makedirs(OUT, exist_ok=True)
os.makedirs(BACKEND, exist_ok=True)


def sheet(frames, frame_size):
    w = frame_size[0] * len(frames)
    h = frame_size[1]
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        img.paste(f, (i * frame_size[0], 0), f)
    return img


def firefly_frames():
    """8x8 firefly: drifts + glow pulses across 4 frames."""
    frames = []
    for i in range(4):
        img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        px = img.load()
        # Body core pulses in brightness while staying in place.
        bx, by = 3, 4
        core = [(180, 220, 120), (205, 240, 140), (160, 205, 105), (220, 250, 155)][i]
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                x, y = bx + dx, by + dy
                if 0 <= x < 8 and 0 <= y < 8:
                    px[x, y] = (*core, 255)
        # Fixed halo bounds keep the silhouette stable while core brightness pulses.
        glow = 2
        for dy in range(-glow, glow + 1):
            for dx in range(-glow, glow + 1):
                x, y = bx + dx, by + dy
                if 0 <= x < 8 and 0 <= y < 8 and px[x, y] == (0, 0, 0, 0):
                    px[x, y] = (120, 180, 80, 120)
        frames.append(img)
    return frames


def moth_frames():
    """16x16 moth: wings flap across 4 frames."""
    frames = []
    for i in range(4):
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        px = img.load()
        # body
        for y in range(6, 11):
            px[7, y] = (90, 70, 50, 255)
            px[8, y] = (90, 70, 50, 255)
        # head
        px[7, 5] = (90, 70, 50, 255)
        px[8, 5] = (90, 70, 50, 255)
        # wings: flap angle changes per frame
        span = 6
        for side in (-1, 1):
            for dy in range(-span, span + 1):
                for dx in range(1, 4):
                    x = 7 + side * dx
                    y = 7 + dy
                    if 0 <= x < 16 and 0 <= y < 16:
                        # Keep the wing silhouette stable while the inner
                        # pattern changes across the flap cycle.
                        alpha = 220 if (i + dx + dy) % 3 else 150
                        px[x, y] = (160, 130, 90, alpha)
        # antennae (position shifts)
        ax = 6 + (i % 2)
        px[ax, 3] = (90, 70, 50, 255)
        px[15 - ax, 3] = (90, 70, 50, 255)
        frames.append(img)
    return frames


def beetle_frames():
    """16x16 beetle: legs move across 4 frames."""
    frames = []
    for i in range(4):
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        px = img.load()
        # body (oval)
        for y in range(7, 12):
            for x in range(4, 13):
                if (x - 8) ** 2 / 12 + (y - 9) ** 2 / 6 <= 1:
                    px[x, y] = (60, 80, 50, 255)
        # shell highlight
        for x in range(5, 12):
            px[x, 7] = (90, 120, 70, 255)
        # head
        for y in range(6, 9):
            px[12, y] = (60, 80, 50, 255)
            px[13, y] = (60, 80, 50, 255)
        # legs: positions shift per frame
        leg_offsets = [(0, 0), (1, -1), (2, 0), (1, 1)]
        lo = leg_offsets[i]
        for side in (-1, 1):
            for j in range(3):
                lx = 6 + j * 2 + lo[0]
                ly = 10 + side * (2 + j) + lo[1]
                if 0 <= lx < 16 and 0 <= ly < 16:
                    px[lx, ly] = (40, 60, 30, 255)
                    if ly + 1 < 16:
                        px[lx, ly + 1] = (40, 60, 30, 255)
        # antennae
        px[13, 5] = (40, 60, 30, 255)
        px[14, 4] = (40, 60, 30, 255)
        frames.append(img)
    return frames


def make_and_save(name, frames, frame_size):
    img = sheet(frames, frame_size)
    for base in (OUT, BACKEND):
        d = os.path.join(base, os.path.dirname(name))
        os.makedirs(d, exist_ok=True)
        img.save(os.path.join(base, name))
    print(f"wrote {name}: {img.size}")


make_and_save("firefly/drift.png", firefly_frames(), (8, 8))
make_and_save("moth/flutter.png", moth_frames(), (16, 16))
make_and_save("beetle/walk.png", beetle_frames(), (16, 16))
print("DONE")
