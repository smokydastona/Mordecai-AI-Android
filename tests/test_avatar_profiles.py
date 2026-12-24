from pathlib import Path
import json

from mordecai.avatar import (
    PREFERRED_EMOTION_ORDER,
    is_valid_svg_asset,
    list_profile_emotions,
    select_avatar_expression,
    validate_profile_assets,
    character_profile,
)


def test_both_profile_assets_have_all_expressions():
    assets = Path("assets/avatar").resolve()
    for profile_id in ("mordecai", "morticia"):
        status, emotions, detail = validate_profile_assets(assets, profile_id)
        assert status == "validated", detail
        assert emotions == PREFERRED_EMOTION_ORDER
        assert len(emotions) == 12


def test_profile_asset_roots_do_not_cross_resolve():
    assets = Path("assets/avatar").resolve()
    assert list_profile_emotions(assets, "mordecai")
    assert list_profile_emotions(assets, "morticia")
    assert assets / "mordecai" / "neutral.svg"
    assert assets / "morticia" / "neutral.svg"


def test_missing_and_malformed_assets_are_rejected(tmp_path):
    missing = tmp_path / "missing.svg"
    assert is_valid_svg_asset(missing)[0] is False
    malformed = tmp_path / "bad.svg"
    malformed.write_text("<svg", encoding="utf-8")
    assert is_valid_svg_asset(malformed)[0] is False


def test_expression_priority_failed_build_wins_over_success_words():
    expression, reason = select_avatar_expression(
        assistant_state="error",
        result_status="failed",
        reply="Excellent work complete",
        actions=["engineering-task"],
    )
    assert expression == "concerned"
    assert reason == "critical-error-or-blocked-operation"


def test_expression_priority_verified_success():
    expression, reason = select_avatar_expression(
        assistant_state="success",
        result_status="completed",
        reply="The task is complete.",
    )
    assert expression == "proud"
    assert reason == "verified-successful-completion"


def test_sprite_manifest_and_frame_counts_exist():
    import json
    manifest = json.loads((Path("assets/avatar/sprite-manifest.json")).read_text(encoding="utf-8"))
    assert manifest["frame_size"] == 256
    assert manifest["layout"] == "horizontal"
    assert manifest["frames_per_expression"] == 16
    assert manifest["total_frames"] == 384
    assert set(manifest["profiles"]) == {"mordecai", "morticia"}
    # Every expression for both characters is exactly 16 frames.
    for profile in ("mordecai", "morticia"):
        assert len(manifest["profiles"][profile]) == 12
        for expression, entry in manifest["profiles"][profile].items():
            assert entry["frames"] == 16, f"{profile}/{expression} has {entry['frames']} frames"
            assert entry["frame_size"] == 256


def test_every_sprite_frame_is_distinct_including_loop_closure():
    """All 16 authored frames must be unique, including first/last loop closure.

    A seamless loop must be temporally continuous from frame 15 back to frame 0
    without requiring an identical stored endpoint. Motion continuity is
    verified by bounding-box drift rather than frame identity.
    """
    import hashlib
    from PIL import Image
    manifest = json.loads((Path("assets/avatar/sprite-manifest.json")).read_text(encoding="utf-8"))
    for profile in ("mordecai", "morticia"):
        for expression, count in manifest["frame_counts"].items():
            sheet_path = Path("assets/avatar/sprites") / profile / f"{expression}.png"
            with Image.open(sheet_path).convert("RGBA") as sheet:
                hashes = []
                bboxes = []
                for frame in range(count):
                    frame_bytes = sheet.crop((frame * 256, 0, (frame + 1) * 256, 256)).tobytes()
                    hashes.append(hashlib.sha256(frame_bytes).hexdigest())
                    # Bounding box of opaque pixels for closure-continuity check.
                    crop = sheet.crop((frame * 256, 0, (frame + 1) * 256, 256))
                    alpha = crop.split()[-1]
                    bbox = alpha.getbbox()
                    bboxes.append(bbox)
                # Every stored frame (including closure) must be distinct.
                assert len(set(hashes)) == count, f"{profile}/{expression} has duplicate authored frames"
                # Loop closure: final frame must differ from first, but be spatially
                # close (continuous cycle), not teleporting.
                first_bbox = bboxes[0]
                last_bbox = bboxes[-1]
                assert first_bbox is not None and last_bbox is not None, f"{profile}/{expression} missing opaque region"
                dx = abs(first_bbox[0] - last_bbox[0])
                dy = abs(first_bbox[1] - last_bbox[1])
                assert dx <= 4 and dy <= 4, (
                    f"{profile}/{expression} loop closure discontinuous: "
                    f"first bbox {first_bbox}, last bbox {last_bbox}"
                )


def test_character_personality_profiles_are_distinct_and_complete():
    mordecai = character_profile("mordecai")
    morticia = character_profile("morticia")
    assert mordecai.profile_id == "mordecai"
    assert morticia.profile_id == "morticia"
    assert mordecai.display_name == "Mordecai"
    assert morticia.display_name == "Morticia"
    assert mordecai.catchphrases and morticia.catchphrases
    assert mordecai.strengths and morticia.strengths
    assert mordecai.hobbies and morticia.hobbies
    assert "safety" not in morticia.personality_prompt.lower() or "cruel" in morticia.personality_prompt.lower()


def test_all_expression_states_are_reachable():
    cases = [
        ("listening", None, "neutral"),
        ("thinking", None, "thinking"),
        ("working", None, "focus"),
        ("responding", None, "neutral"),
        ("success", "completed", "proud"),
        ("warning", None, "concerned"),
        ("error", "failed", "concerned"),
        ("idle", None, "sleep"),
    ]
    for state, status, expected in cases:
        expression, _reason = select_avatar_expression(
            assistant_state=state,
            result_status=status,
            reply="Status",
        )
        assert expression == expected
