from __future__ import annotations

import hashlib
import json
import math
import sys
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance


FRAME_COUNTS = {
    "neutral": 8,
    "proud": 8,
    "concerned": 8,
    "unimpressed": 8,
    "sleep": 8,
    "happy": 12,
    "intrigued": 12,
    "thinking": 12,
    "wise-smirk": 12,
    "laughing": 16,
    "surprised": 16,
    "focus": 12,
}
FRAME_SIZE = 256


def _shifted(base: Image.Image, frame: int, count: int, emotion: str) -> Image.Image:
    progress = frame / count
    phase = progress * 2 * math.pi
    dx = int(round(math.sin(phase) * (3 if emotion in {"laughing", "proud", "surprised"} else 2)))
    dy = int(round(math.cos(phase) * (2 if emotion in {"laughing", "sleep", "proud"} else 1)))
    dx += ((frame * 5) % 3) - 1
    dy += ((frame * 7) % 3) - 1
    shifted = base.transform(
        base.size,
        Image.Transform.AFFINE,
        (1, 0, -dx, 0, 1, -dy),
        resample=Image.Resampling.BILINEAR,
        fillcolor=(20, 20, 24, 255),
    )
    return ImageEnhance.Brightness(shifted).enhance(1.0 + 0.012 * math.sin(phase) + frame * 0.001)


def _draw_profile_effect(draw: ImageDraw.ImageDraw, profile: str, emotion: str, frame: int, count: int) -> None:
    progress = frame / count
    phase = progress * 2 * math.pi
    alpha = int(70 + 70 * ((math.sin(phase) + 1) / 2))
    blink = emotion in {"neutral", "happy", "thinking", "focus", "concerned", "intrigued", "proud", "unimpressed", "wise-smirk"}
    blink_phase = (frame % max(4, count // 3)) == 0
    if blink and blink_phase:
        draw.line((86, 102, 112, 102), fill=(20, 18, 20, 220), width=3)
        draw.line((142, 102, 168, 102), fill=(20, 18, 20, 220), width=3)

    brow_lift = int(round(3 * math.sin(phase)))
    if emotion in {"concerned", "intrigued", "surprised", "unimpressed", "wise-smirk", "thinking"}:
        draw.line((82, 88 - brow_lift, 112, 84 - brow_lift), fill=(82, 54, 42, 180), width=2)
        draw.line((142, 84 - brow_lift, 172, 88 - brow_lift), fill=(82, 54, 42, 180), width=2)

    if emotion in {"happy", "laughing", "proud", "wise-smirk"}:
        mouth_open = int(round(4 * math.sin(phase)))
        if emotion == "laughing":
            draw.ellipse((112, 164 - mouth_open, 144, 178 + mouth_open), outline=(70, 34, 34, 230), width=3)
            draw.line((112, 172, 144, 172), fill=(70, 34, 34, 230), width=2)
        else:
            draw.arc((112, 158, 144, 178), 10, 170, fill=(88, 48, 42, 220), width=2)

    if emotion == "surprised":
        eye_open = int(round(3 * (1 - math.sin(phase))))
        draw.ellipse((86 - eye_open, 96 - eye_open, 112 + eye_open, 108 + eye_open), outline=(40, 38, 42, 220), width=2)
        draw.ellipse((144 - eye_open, 96 - eye_open, 170 + eye_open, 108 + eye_open), outline=(40, 38, 42, 220), width=2)
        draw.ellipse((118, 164, 138, 184), outline=(70, 34, 34, 220), width=3)

    if emotion in {"thinking", "intrigued"}:
        eye_x = int(round(4 * math.sin(phase)))
        draw.ellipse((124 + eye_x, 96, 132 + eye_x, 104), fill=(35, 48, 58, 180))
        draw.ellipse((156 + eye_x, 96, 164 + eye_x, 104), fill=(35, 48, 58, 180))

    if emotion == "sleep":
        y = int(round(2 * math.sin(phase)))
        draw.arc((82, 96 + y, 112, 108 + y), 20, 160, fill=(55, 45, 45, 220), width=2)
        draw.arc((144, 96 + y, 174, 108 + y), 20, 160, fill=(55, 45, 45, 220), width=2)
        draw.ellipse((198 + int(3 * math.sin(phase)), 42, 210 + int(3 * math.sin(phase)), 54), outline=(190, 210, 255, alpha), width=2)

    if profile == "morticia":
        if emotion == "happy":
            draw.ellipse((192, 54, 198, 60), fill=(255, 215, 90, alpha))
        elif emotion == "thinking":
            draw.arc((106, 12, 150, 56), 200, 340, fill=(150, 190, 255, alpha), width=2)
        elif emotion == "wise-smirk":
            draw.ellipse((198, 92, 202, 96), fill=(255, 220, 120, alpha))
        elif emotion == "sleep":
            draw.ellipse((196 + int(3 * math.sin(phase)), 44, 208 + int(3 * math.sin(phase)), 54), outline=(190, 210, 255, alpha), width=2)
        elif emotion == "intrigued":
            cx = 205 + int(4 * math.sin(phase))
            draw.ellipse((cx - 2, 66, cx + 2, 70), fill=(255, 225, 130, alpha))
    else:
        if emotion in {"thinking", "focus"}:
            draw.line((86, 84, 104, 84), fill=(180, 200, 220, alpha), width=2)
        elif emotion == "proud":
            draw.line((74, 138, 182, 138), fill=(205, 180, 120, alpha), width=2)
        elif emotion == "laughing":
            draw.ellipse((118 - 8, 148, 126, 156), outline=(255, 220, 170, alpha), width=2)
        elif emotion == "unimpressed":
            draw.line((164, 74, 184, 68), fill=(220, 220, 220, alpha), width=2)


def generate_sprite_sheets(source_root: Path, output_root: Path) -> dict[str, object]:
    manifest = {"frame_size": FRAME_SIZE, "layout": "horizontal", "frame_counts": FRAME_COUNTS, "profiles": {}}
    for profile in ("mordecai", "morticia"):
        profile_entries = {}
        profile_output = output_root / "sprites" / profile
        profile_output.mkdir(parents=True, exist_ok=True)
        for emotion, count in FRAME_COUNTS.items():
            source = source_root / profile / f"{emotion}.png"
            if not source.is_file():
                raise FileNotFoundError(f"Missing source avatar: {source}")
            base = Image.open(source).convert("RGBA").resize((FRAME_SIZE, FRAME_SIZE), Image.Resampling.LANCZOS)
            sheet = Image.new("RGBA", (FRAME_SIZE * count, FRAME_SIZE), (20, 20, 24, 255))
            for frame in range(count):
                frame_image = _shifted(base, frame, count, emotion)
                overlay = Image.new("RGBA", frame_image.size, (0, 0, 0, 0))
                draw = ImageDraw.Draw(overlay)
                _draw_profile_effect(draw, profile, emotion, frame, count)
                frame_image = Image.alpha_composite(frame_image, overlay)
                sheet.paste(frame_image, (frame * FRAME_SIZE, 0))
            frame_hashes = set()
            for frame in range(count):
                frame_bytes = sheet.crop((frame * FRAME_SIZE, 0, (frame + 1) * FRAME_SIZE, FRAME_SIZE)).tobytes()
                frame_hashes.add(hashlib.sha256(frame_bytes).hexdigest())
            if len(frame_hashes) != count:
                raise RuntimeError(
                    f"{profile}/{emotion} has duplicate frames: {len(frame_hashes)} unique of {count}"
                )
            sheet_path = profile_output / f"{emotion}.png"
            sheet.save(sheet_path, optimize=True)
            profile_entries[emotion] = {
                "path": f"avatar/sprites/{profile}/{emotion}.png",
                "frames": count,
                "frame_size": FRAME_SIZE,
                "sha256": hashlib.sha256(sheet_path.read_bytes()).hexdigest(),
            }
        manifest["profiles"][profile] = profile_entries
    output_root.mkdir(parents=True, exist_ok=True)
    (output_root / "sprite-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    source_root = Path("android-shell/src/main/assets/avatar").resolve()
    output_root = Path("android-shell/src/main/assets").resolve()
    manifest = generate_sprite_sheets(source_root, output_root)
    backend_avatar_root = Path("assets/avatar").resolve()
    backend_sprite_root = backend_avatar_root / "sprites"
    backend_sprite_root.parent.mkdir(parents=True, exist_ok=True)
    if backend_sprite_root.exists():
        shutil.rmtree(backend_sprite_root)
    shutil.copytree(output_root / "sprites", backend_sprite_root)
    (backend_avatar_root / "sprite-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Generated {len(FRAME_COUNTS) * 2} avatar sprite sheets")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"SPRITE_GENERATION_FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)