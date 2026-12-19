"""Brooklyn/New York voice-design profiles for Mordecai (stdlib-only).

Engines (verified upstream 2026-12-13):
* Qwen3-TTS 1.7B VoiceDesign — Apache-2.0 code *and* weights
  (``Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`` on Hugging Face;
  ``github.com/QwenLM/Qwen3-TTS``). One model, custom voices from
  natural-language instructions via ``Qwen3TTSModel.generate_voice_design
  (text=, language=, instruct=)`` from the ``qwen-tts`` package
  (torch, bfloat16, flash-attention recommended upstream).
  BF16 weights are ~3.83 GB / 1.92B params, so the default deployment is
  a server-class host or a quantized build (18 quantizations were listed
  on the model tree at audit time) — NOT an older phone at BF16.
* Kokoro-82M — Apache-2.0, 82M params, ``KPipeline(lang_code='a')`` with
  preset voices (verified example: ``af_heart``). Lightweight/phone-class
  candidate, but presets are general American voices.

Honesty constraints encoded here:
* ``accent_guaranteed`` is False for every profile. A VoiceDesign prompt
  steers the voice; it does not guarantee an authentic Brooklyn accent.
  Accent quality must be judged from generated samples on the operator's
  hardware before any profile is claimed as "the Mordecai voice".
* Qwen profiles require operator approval (voice cloning/design class),
  matching the existing voice-catalog policy gates.
* Nothing here executes synthesis: ``generation_payload`` builds the exact
  upstream kwargs; actually running a 1.7B model is a separate,
  operator-approved, server-side step. Piper remains the on-phone TTS.
"""
from __future__ import annotations

import importlib.util
from dataclasses import dataclass

QWEN_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
QWEN_MODEL_URL = "https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
QWEN_REPO_URL = "https://github.com/QwenLM/Qwen3-TTS"
QWEN_LICENSE = "Apache-2.0"
QWEN_PARAMS_BF16 = 1_916_676_352
QWEN_BF16_BYTES = 3_833_402_552  # ~3.57 GiB, HF safetensors total at audit time
QWEN_QUANTIZATIONS_LISTED = 18  # model-tree quantizations at audit time (re-verify)
QWEN_PYTHON_PACKAGE = "qwen-tts"

KOKORO_MODEL_ID = "hexgrad/Kokoro-82M"
KOKORO_LICENSE = "Apache-2.0"
KOKORO_PARAMS = 82_000_000

ACCENT_STYLES = ("authentic_brooklyn", "general_nyc", "classic_new_york")
GENDERS = ("male", "female")


@dataclass(frozen=True)
class VoiceDesignProfile:
    profile_id: str
    display_name: str
    gender: str
    accent_style: str
    register: str
    personality: str
    delivery: str
    instruction: str  # natural-language VoiceDesign `instruct=`
    engine: str = "qwen3-tts-voicedesign"
    model_id: str = QWEN_MODEL_ID
    license: str = QWEN_LICENSE
    language: str = "English"
    runtime_fit: str = "server"
    requires_operator_approval: bool = True
    accent_guaranteed: bool = False

    def __post_init__(self) -> None:
        if self.gender not in GENDERS:
            raise ValueError(f"gender must be one of {GENDERS}, got {self.gender!r}")
        if self.accent_style not in ACCENT_STYLES:
            raise ValueError(f"accent_style must be one of {ACCENT_STYLES}, got {self.accent_style!r}")
        if not self.instruction.strip():
            raise ValueError("voice-design instruction must not be empty")

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def _profile(profile_id: str, display_name: str, gender: str, style: str,
             register: str, personality: str, delivery: str, instruction: str) -> VoiceDesignProfile:
    return VoiceDesignProfile(
        profile_id=profile_id, display_name=display_name, gender=gender,
        accent_style=style, register=register, personality=personality,
        delivery=delivery, instruction=instruction)


# The two "authentic_brooklyn" instructions are the operator-supplied
# VoiceDesign prompts (line-wrapped in the source message; joined here).
# "general_nyc" softens toward a subtle city accent; "classic_new_york"
# targets the recognizable old-school accent. All three are switchable.
VOICE_DESIGN_PROFILES: tuple[VoiceDesignProfile, ...] = (
    _profile(
        "brooklyn-male-authentic", "Brooklyn Male — New York Native (Authentic)", "male",
        "authentic_brooklyn", "Mid-to-low register",
        "Confident, conversational, slightly gritty",
        "Natural New York speech, not exaggerated.",
        "A mature male voice, born and raised in Brooklyn, New York. Authentic "
        "working-class New York City accent, distinctive New York vowel "
        "pronunciation, deep warm slightly raspy voice, confident "
        "conversational delivery. Natural pacing, no exaggerated stereotypical accent."),
    _profile(
        "brooklyn-female-authentic", "Brooklyn Female — New York Native (Authentic)", "female",
        "authentic_brooklyn", "Medium register",
        "Confident, witty, approachable",
        "Expressive, natural conversational speech.",
        "A mature female voice, born and raised in Brooklyn, New York. Authentic "
        "New York City accent with recognizable Brooklyn vowel characteristics. "
        "Warm, slightly husky, confident voice, expressive conversational "
        "delivery, natural rhythm and realistic pronunciation. "
        "Avoid exaggerated caricature."),
    _profile(
        "nyc-male-general", "New York Male — General NYC (Subtle)", "male",
        "general_nyc", "Mid-to-low register",
        "Confident, conversational",
        "Subtle city accent, relaxed natural pacing.",
        "A mature male voice born and raised in New York City. A general, "
        "subtle New York accent rather than a strong borough accent. Warm "
        "mid-to-low register, confident conversational delivery, natural "
        "pacing. Avoid caricature and exaggerated stereotypical accent."),
    _profile(
        "nyc-female-general", "New York Female — General NYC (Subtle)", "female",
        "general_nyc", "Medium register",
        "Confident, approachable",
        "Light city accent, expressive conversational delivery.",
        "A mature female voice born and raised in New York City. A general, "
        "subtle New York accent rather than a strong borough accent. Warm, "
        "confident voice, expressive conversational delivery, natural rhythm "
        "and realistic pronunciation. Avoid exaggerated caricature."),
    _profile(
        "classic-ny-male", "Classic New York Male (Old-School)", "male",
        "classic_new_york", "Mid-to-low, slightly gravelly register",
        "Seasoned, confident, characterful",
        "Recognizable old-school New York character, kept natural.",
        "A mature male voice with a classic old-school New York City accent, "
        "the recognizable mid-20th-century New York sound. Distinctive New "
        "York vowel pronunciation, warm slightly gravelly timbre, seasoned "
        "confident delivery. Natural and characterful without becoming a "
        "caricature or a stage impression."),
    _profile(
        "classic-ny-female", "Classic New York Female (Old-School)", "female",
        "classic_new_york", "Medium, slightly husky register",
        "Seasoned, confident, witty",
        "Recognizable old-school New York character, kept natural.",
        "A mature female voice with a classic old-school New York City accent, "
        "the recognizable mid-20th-century New York sound. Distinctive New "
        "York vowel pronunciation, warm slightly husky timbre, confident "
        "expressive delivery. Natural and characterful without becoming a "
        "caricature or a stage impression."),
)

DEFAULT_PROFILE_ID = "brooklyn-male-authentic"

KOKORO_ALTERNATIVE = {
    "engine": "kokoro-82m",
    "model_id": KOKORO_MODEL_ID,
    "license": KOKORO_LICENSE,
    "parameters": KOKORO_PARAMS,
    "runtime_fit": "phone",
    "python_package": "kokoro",
    "api": "KPipeline(lang_code='a')(text, voice=<preset>, speed=1)",
    "verified_example_voice": "af_heart",
    "preset_note": ("Preset IDs follow the af_*/am_* family (American female/male); "
                    "enumerate the exact preset list from the model repo SAMPLES.md "
                    "at install time -- only af_heart was verified by name in this audit."),
    "accent_guaranteed": False,
    "note": ("Lightweight fallback for on-phone synthesis if/when adopted; presets "
             "are general American voices, not Brooklyn-designed voices."),
}


def profiles_by_style(style: str) -> list[VoiceDesignProfile]:
    if style not in ACCENT_STYLES:
        raise ValueError(f"unknown accent style {style!r}; expected one of {ACCENT_STYLES}")
    return [p for p in VOICE_DESIGN_PROFILES if p.accent_style == style]


def select_profile(gender: str | None = None, style: str | None = None,
                   *, default_id: str = DEFAULT_PROFILE_ID) -> VoiceDesignProfile:
    by_id = {p.profile_id: p for p in VOICE_DESIGN_PROFILES}
    if gender is None and style is None:
        return by_id[default_id]
    matches = [p for p in VOICE_DESIGN_PROFILES
               if (gender is None or p.gender == gender) and (style is None or p.accent_style == style)]
    if not matches:
        raise ValueError(
            f"no voice profile for gender={gender!r} style={style!r}; "
            f"genders={GENDERS} styles={ACCENT_STYLES}")
    return matches[0]


def generation_payload(profile: VoiceDesignProfile, text: str) -> dict:
    """Exact kwargs for upstream `Qwen3TTSModel.generate_voice_design(...)`."""
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("cannot synthesize empty text")
    return {"text": cleaned, "language": profile.language, "instruct": profile.instruction}


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, AttributeError):
        return False


def probe_engines() -> dict:
    """Honest availability: importable python package, nothing more claimed."""
    return {
        "qwen3-tts-voicedesign": {
            "available": _module_available("qwen_tts"),
            "python_package": QWEN_PYTHON_PACKAGE,
            "module": "qwen_tts",
            "model_id": QWEN_MODEL_ID,
            "license": QWEN_LICENSE,
            "runtime_fit": "server",
            "requires_operator_approval": True,
            "note": ("Server-class 1.7B model; needs torch (+GPU recommended upstream). "
                     "Quantized builds or a separate TTS host for older phones."),
        },
        "kokoro-82m": {
            "available": _module_available("kokoro"),
            "python_package": "kokoro",
            "module": "kokoro",
            "model_id": KOKORO_MODEL_ID,
            "license": KOKORO_LICENSE,
            "runtime_fit": "phone",
            "requires_operator_approval": False,
            "note": "82M preset-voice TTS; candidate phone fallback, not Brooklyn-designed.",
        },
    }


def phone_fit(total_ram_gb: float | None) -> dict:
    """Rough fit estimates -- a catalogue entry is not proof it runs.
    Benchmark tok/s, memory, thermals and battery on the actual device."""
    from mordecai.engineering.routing import device_can_run_model

    bf16_gb = round(QWEN_BF16_BYTES / 1e9, 2)
    # ~0.5 bytes/param quantized weights estimate (e.g. Q4-class); codec/tokenizer
    # and runtime overhead are covered only roughly by the estimator's headroom.
    q4_gb = round(QWEN_PARAMS_BF16 * 0.5 / 1e9, 2)
    kokoro_gb = round(KOKORO_PARAMS * 4 / 1e9, 2)  # fp32-order estimate
    return {
        "qwen3_tts_1.7b_bf16": {"weights_gb": bf16_gb,
                                **device_can_run_model(bf16_gb, 4096, total_ram_gb)},
        "qwen3_tts_1.7b_quantized_estimate": {"weights_gb": q4_gb,
                                              **device_can_run_model(q4_gb, 4096, total_ram_gb)},
        "kokoro_82m": {"weights_gb": kokoro_gb,
                       **device_can_run_model(kokoro_gb, 4096, total_ram_gb)},
        "recommendation": ("Piper stays the proven on-phone baseline. Qwen3-TTS is "
                           "server/quantized-host territory for older Android hardware; "
                           "Kokoro is the phone-class candidate to benchmark if a "
                           "second on-device voice is wanted."),
    }


def voice_design_summary() -> dict:
    return {
        "primary_engine": "qwen3-tts-voicedesign",
        "model_id": QWEN_MODEL_ID,
        "model_url": QWEN_MODEL_URL,
        "repo_url": QWEN_REPO_URL,
        "license": QWEN_LICENSE,
        "default_profile_id": DEFAULT_PROFILE_ID,
        "accent_styles": list(ACCENT_STYLES),
        "accent_guaranteed": False,
        "profiles": [p.to_dict() for p in VOICE_DESIGN_PROFILES],
        "kokoro_alternative": dict(KOKORO_ALTERNATIVE),
        "engines": probe_engines(),
        "policy_notes": [
            "Voice-design/cloning-class generation requires explicit operator approval.",
            "A VoiceDesign instruction steers the voice; an authentic Brooklyn accent is not guaranteed -- judge generated samples before adopting a profile.",
            "1.7B BF16 (~3.57 GiB weights) is server-class; older phones should use a quantized build or delegate to a separate TTS host. Piper remains the on-phone baseline.",
            "Managed model downloads must flow through SafeHttpClient/allowlist like other Mordecai assets.",
        ],
    }
