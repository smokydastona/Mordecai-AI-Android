"""Brooklyn/New York Qwen3-TTS VoiceDesign profiles (stdlib-only)."""
import pytest

from mordecai.engineering.catalogue import load_catalogue
from mordecai.engineering.voices import (
    ACCENT_STYLES, DEFAULT_PROFILE_ID, KOKORO_ALTERNATIVE, VOICE_DESIGN_PROFILES,
    generation_payload, phone_fit, probe_engines, select_profile, voice_design_summary,
)


def test_six_profiles_cover_gender_by_accent_matrix():
    assert len(VOICE_DESIGN_PROFILES) == 6
    combos = {(p.gender, p.accent_style) for p in VOICE_DESIGN_PROFILES}
    assert combos == {(g, s) for g in ("male", "female") for s in ACCENT_STYLES}
    assert len({p.profile_id for p in VOICE_DESIGN_PROFILES}) == 6


def test_authentic_profiles_carry_operator_instructions():
    male = select_profile("male", "authentic_brooklyn")
    assert "born and raised in Brooklyn, New York" in male.instruction
    assert "slightly raspy" in male.instruction
    assert "Mid-to-low register" == male.register
    female = select_profile("female", "authentic_brooklyn")
    assert "born and raised in Brooklyn, New York" in female.instruction
    assert "slightly husky" in female.instruction
    assert "Avoid exaggerated caricature" in female.instruction


def test_every_profile_is_honest_about_accent_and_approval():
    for p in VOICE_DESIGN_PROFILES:
        assert p.accent_guaranteed is False
        assert p.requires_operator_approval is True
        assert p.license == "Apache-2.0"
        assert p.model_id == "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
        assert p.instruction.strip()


def test_default_and_selection():
    assert select_profile().profile_id == DEFAULT_PROFILE_ID == "brooklyn-male-authentic"
    assert select_profile("female", "classic_new_york").profile_id == "classic-ny-female"
    assert select_profile(style="general_nyc").accent_style == "general_nyc"
    with pytest.raises(ValueError):
        select_profile("male", "southern_drawl")
    with pytest.raises(ValueError):
        select_profile("nonbinary", "general_nyc")


def test_generation_payload_matches_upstream_api():
    payload = generation_payload(select_profile("female", "authentic_brooklyn"), "  Coffee, regular.  ")
    assert payload == {
        "text": "Coffee, regular.",
        "language": "English",
        "instruct": select_profile("female", "authentic_brooklyn").instruction,
    }
    with pytest.raises(ValueError):
        generation_payload(select_profile(), "   ")


def test_probe_and_phone_fit_are_honest():
    engines = probe_engines()
    assert set(engines) == {"qwen3-tts-voicedesign", "kokoro-82m"}
    for info in engines.values():
        assert isinstance(info["available"], bool)
    unknown = phone_fit(None)
    assert unknown["qwen3_tts_1.7b_bf16"]["fits"] is False  # unknown RAM: benchmark first
    roomy = phone_fit(16.0)
    assert roomy["qwen3_tts_1.7b_bf16"]["fits"] is True
    small = phone_fit(4.0)
    assert small["qwen3_tts_1.7b_bf16"]["fits"] is False
    assert small["kokoro_82m"]["fits"] is True


def test_summary_and_catalogue_entries():
    summary = voice_design_summary()
    assert summary["accent_guaranteed"] is False
    assert len(summary["profiles"]) == 6
    assert summary["kokoro_alternative"]["license"] == "Apache-2.0"
    assert KOKORO_ALTERNATIVE["verified_example_voice"] == "af_heart"
    cat = load_catalogue()
    qwen = cat.by_name("Qwen3-TTS")
    assert qwen is not None and qwen.license_status == "verified"
    assert qwen.disposition == "selective_adaptation"
    kokoro = cat.by_name("Kokoro")
    assert kokoro.license == "Apache-2.0" and kokoro.disposition == "selective_adaptation"
