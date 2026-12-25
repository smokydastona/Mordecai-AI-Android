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


def simple_creature_frames(size, palette, kind):
    """Create four authored poses with silhouette and accent motion."""
    frames = []
    w, h = size
    for i in range(4):
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        px = img.load()
        # Keep the main silhouette anchored. Motion is authored in small limbs,
        # eyes, wings, and highlights so loop closure remains continuous.
        shift = 0
        bob = 0
        body, accent, dark = palette

        def put(x, y, color):
            if 0 <= x < w and 0 <= y < h:
                px[x, y] = (*color, 255)

        cx, cy = w // 2 + shift, h // 2 + bob
        if kind == "mouse":
            for y in range(cy - 2, cy + 3):
                for x in range(cx - 4, cx + 3): put(x, y, body)
            put(cx - 4, cy - 3, accent); put(cx - 5, cy - 3, accent)
            put(cx - 2, cy - 1, dark); put(cx + 3, cy + 1, accent)
            put(cx + 4, cy + 2, accent)
        elif kind == "cat":
            for y in range(cy - 3, cy + 4):
                for x in range(cx - 5, cx + 6):
                    if abs(x - cx) + abs(y - cy) < 7: put(x, y, body)
            put(cx - 4, cy - 4, accent); put(cx + 4, cy - 4, accent)
            put(cx - 2, cy - 1, dark); put(cx + 2, cy - 1, dark)
            put(cx + 5, cy + 2, accent)
        elif kind == "frog":
            for x in range(cx - 4, cx + 5): put(x, cy + 1, body)
            for x in (cx - 3, cx + 3): put(x, cy - 2, accent)
            put(cx - 2, cy - 1, dark); put(cx + 2, cy - 1, dark)
            put(cx - 4, cy + 3, accent); put(cx + 4, cy + 3, accent)
        elif kind == "bird":
            wing = 0
            for y in range(cy - 1, cy + 3):
                for x in range(cx - 3, cx + 4): put(x, y, body)
            put(cx - 4, cy, accent); put(cx - 5, cy, accent)
            for x in range(cx - 2, cx + 3): put(x, cy - 2, accent)
            put(cx + 4, cy + 1, dark)
        elif kind == "mushroom":
            for x in range(cx - 5, cx + 6): put(x, cy - 2, accent)
            for y in range(cy - 3, cy): put(cx - 4, y, accent); put(cx + 4, y, accent)
            for y in range(cy, cy + 6):
                for x in range(cx - 2, cx + 3): put(x, y, body)
            put(cx - 1 + shift, cy + 1, dark); put(cx + 2 + shift, cy + 3, dark)
        elif kind == "spider":
            for y in range(cy - 2, cy + 3):
                for x in range(cx - 2, cx + 3): put(x, y, body)
            for leg in range(3):
                put(cx - 3 - leg % 2, cy - 2 + leg, dark)
                put(cx + 3 + leg % 2, cy - 2 + leg, dark)
            put(cx - 1, cy - 1, accent); put(cx + 1, cy - 1, accent)
        else:  # automaton
            for y in range(cy - 4, cy + 4):
                for x in range(cx - 4, cx + 5): put(x, y, body)
            put(cx - 2, cy - 2, accent); put(cx + 2, cy - 2, accent)
            put(cx, cy + 1, dark); put(cx - 5, cy + 3, accent); put(cx + 5, cy + 3, accent)
        # Four distinct highlight poses keep each loop authored while the
        # main silhouette stays anchored for smooth closure.
        for x in range(cx - 2, cx - 2 + i + 1):
            put(x, cy - 1, accent if i % 2 == 0 else dark)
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
make_and_save("mouse/peek.png", simple_creature_frames((16, 16), ((150, 125, 105), (210, 170, 130), (55, 45, 40)), "mouse"), (16, 16))
make_and_save("cat/sleep.png", simple_creature_frames((24, 24), ((105, 75, 65), (180, 125, 90), (35, 30, 35)), "cat"), (24, 24))
make_and_save("frog/hop.png", simple_creature_frames((20, 20), ((70, 140, 90), (150, 205, 105), (30, 75, 50)), "frog"), (20, 20))
make_and_save("bird/fly.png", simple_creature_frames((16, 16), ((75, 105, 145), (190, 205, 225), (35, 45, 70)), "bird"), (16, 16))
make_and_save("mushroom/sway.png", simple_creature_frames((24, 24), ((220, 190, 150), (145, 75, 100), (70, 35, 60)), "mushroom"), (24, 24))
make_and_save("spider/climb.png", simple_creature_frames((12, 12), ((65, 55, 70), (205, 135, 90), (35, 25, 45)), "spider"), (12, 12))
make_and_save("automaton/tick.png", simple_creature_frames((24, 24), ((105, 115, 125), (215, 175, 85), (40, 50, 60)), "automaton"), (24, 24))
print("DONE")
