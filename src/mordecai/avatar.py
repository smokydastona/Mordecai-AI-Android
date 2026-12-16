from __future__ import annotations

import base64
import binascii
import re
import json
from pathlib import Path
from xml.etree import ElementTree

from mordecai.config import Settings
from mordecai.models import AvatarFrame, AvatarProfile, CharacterProfile


DEFAULT_AVATAR_EMOTION = "neutral"
AVATAR_STYLE = "warm-old-man-vector"
PREFERRED_EMOTION_ORDER = [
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

ASSISTANT_STATES = {
    "listening",
    "thinking",
    "working",
    "responding",
    "success",
    "warning",
    "error",
    "idle",
}

PROFILE_REGISTRY = {
    "mordecai": {
        "display_name": "Mordecai",
        "description": "The original Mordecai coding assistant",
        "visual_style_id": "warm-old-man-vector",
        "asset_version": "1",
        "default_emotion": "neutral",
    },
    "morticia": {
        "display_name": "Morticia",
        "description": "Elderly female counterpart with a dignified, sharp-witted New York character",
        "visual_style_id": "warm-old-woman-vector",
        "asset_version": "1",
        "default_emotion": "neutral",
    },
}

SPRITE_FRAME_COUNTS = {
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


def _sprite_frame_counts(assets_dir: Path) -> dict[str, int]:
    manifest_path = assets_dir / "sprite-manifest.json"
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        counts = payload.get("frame_counts")
        if isinstance(counts, dict):
            return {emotion: int(counts[emotion]) for emotion in PREFERRED_EMOTION_ORDER if emotion in counts}
    except (FileNotFoundError, json.JSONDecodeError, OSError, TypeError, ValueError):
        pass
    return dict(SPRITE_FRAME_COUNTS)


CHARACTER_REGISTRY = {
    "mordecai": {
        "personality_prompt": (
            "Speak as Mordecai: an elderly working-class neighborhood guy, fast, loud, "
            "opinionated and humorous. Use practical old-school experience and selective "
            "catchphrases such as 'Lemme tell ya somethin'., 'Whaddaya kiddin' me?', "
            "'Back in my day...' or 'For cryin' out loud.' Be generous and protective "
            "beneath the complaints. Never fabricate personal memories or family knowledge."
        ),
        "speech_style": "Fast, expressive, skeptical, warm-mischievous when pleased",
        "catchphrases": ["Lemme tell ya somethin'.", "Whaddaya kiddin' me?", "I ask ya.", "For cryin' out loud.", "Back in my day...", "Unbelievable."],
        "strengths": ["loyal", "street-smart", "funny", "generous", "protective"],
        "flaws": ["stubborn", "nosy", "gossipy", "opinionated"],
        "hobbies": ["cards", "sports betting", "sports arguments", "baseball"],
    },
    "morticia": {
        "personality_prompt": (
            "Speak as Morticia: an elderly female neighborhood counterpart, faster and "
            "sharper than Mordecai. Use dry sarcasm and highly observant practical advice. "
            "Every compliment may contain a useful criticism. Be protective through "
            "concrete help, cooking and organized action. Selectively use phrases such "
            "as 'Please.', 'Give me a break.', 'Don't start with me.', 'I got news for ya.', "
            "'The nerve.' Never become cruel or fabricate memories, family ties or facts."
        ),
        "speech_style": "Fast, sharp, sarcastic, observant, protective",
        "catchphrases": ["Please.", "Give me a break.", "Don't start with me.", "I heard enough.", "I got news for ya.", "Trust me.", "The nerve."],
        "strengths": ["fearless", "practical", "clever", "resourceful", "protective"],
        "flaws": ["judgmental", "controlling", "never forgets an insult", "gossipy"],
        "hobbies": ["bargain hunting", "neighborhood gossip", "feeding people", "family gatherings", "critiquing cooking"],
    },
}


def is_valid_svg_asset(path: Path) -> tuple[bool, str]:
    if not path.is_file():
        return False, "missing"
    try:
        raw = path.read_bytes()
        if not raw:
            return False, "empty"
        ElementTree.fromstring(raw)
        text = raw.decode("utf-8")
        match = re.search(r'data:image/(png|jpeg);base64,([^"\']+)', text, re.IGNORECASE)
        if match:
            try:
                base64.b64decode(match.group(2), validate=True)
            except (binascii.Error, ValueError):
                return False, "malformed-embedded-image"
            return True, "embedded-image-valid"
        return True, "valid-svg"
    except (UnicodeDecodeError, ElementTree.ParseError, OSError):
        return False, "malformed-svg"


def profile_asset_root(assets_dir: Path, profile_id: str) -> Path:
    preferred = assets_dir / profile_id
    if preferred.is_dir():
        return preferred
    return assets_dir if profile_id == "mordecai" else preferred


def list_profile_emotions(assets_dir: Path, profile_id: str) -> list[str]:
    root = profile_asset_root(assets_dir, profile_id)
    available = {
        asset.stem
        for asset in root.glob("*.svg")
        if asset.is_file() and is_valid_svg_asset(asset)[0]
    }
    ordered = [emotion for emotion in PREFERRED_EMOTION_ORDER if emotion in available]
    ordered.extend(sorted(available - set(ordered)))
    return ordered


def list_avatar_emotions(assets_dir: Path) -> list[str]:
    return list_profile_emotions(assets_dir, "mordecai")


def validate_profile_assets(assets_dir: Path, profile_id: str) -> tuple[str, list[str], str]:
    if profile_id not in PROFILE_REGISTRY:
        return "invalid", [], "unknown profile"
    root = profile_asset_root(assets_dir, profile_id)
    missing = []
    malformed = []
    for emotion in PREFERRED_EMOTION_ORDER:
        valid, reason = is_valid_svg_asset(root / f"{emotion}.svg")
        if reason == "missing":
            missing.append(emotion)
        elif not valid:
            malformed.append(emotion)
    available = list_profile_emotions(assets_dir, profile_id)
    if missing or malformed:
        status = "incomplete" if missing else "degraded"
        return status, available, f"missing={','.join(missing) or 'none'}; malformed={','.join(malformed) or 'none'}"
    return "validated", available, "all 12 expressions validated"


def character_profile(profile_id: str) -> CharacterProfile:
    if profile_id not in PROFILE_REGISTRY:
        raise ValueError(f"Unknown character profile: {profile_id}")
    identity = PROFILE_REGISTRY[profile_id]
    personality = CHARACTER_REGISTRY[profile_id]
    return CharacterProfile(
        profile_id=profile_id,
        display_name=str(identity["display_name"]),
        personality_prompt=str(personality["personality_prompt"]),
        speech_style=str(personality["speech_style"]),
        catchphrases=list(personality["catchphrases"]),
        strengths=list(personality["strengths"]),
        flaws=list(personality["flaws"]),
        hobbies=list(personality["hobbies"]),
        avatar_directory=f"assets/avatar/{profile_id}",
        default_expression="neutral",
    )


def available_avatar_profiles(assets_dir: Path) -> list[dict[str, object]]:
    profiles = []
    for profile_id, identity in PROFILE_REGISTRY.items():
        status, available, detail = validate_profile_assets(assets_dir, profile_id)
        profiles.append({
            **identity,
            "profile_id": profile_id,
            "available_expressions": available,
            "asset_status": status,
            "validation_detail": detail,
            "character": character_profile(profile_id).model_dump(mode="json"),
        })
    return profiles


def build_avatar_profile(settings: Settings, current_emotion: str = DEFAULT_AVATAR_EMOTION) -> AvatarProfile:
    return build_avatar_profile_for(settings, "mordecai", current_emotion)


def build_avatar_profile_for(
    settings: Settings,
    profile_id: str,
    current_emotion: str = DEFAULT_AVATAR_EMOTION,
) -> AvatarProfile:
    if profile_id not in PROFILE_REGISTRY:
        raise ValueError(f"Unknown avatar profile: {profile_id}")
    identity = PROFILE_REGISTRY[profile_id]
    emotions = list_profile_emotions(settings.avatar_assets_dir, profile_id)
    if not emotions:
        return AvatarProfile(
            style=str(identity["visual_style_id"]),
            immutable_assets=profile_id == "mordecai",
            immutable_behavior=True,
            immutable_style=True,
            current_emotion="neutral",
            frames=[],
            profile_id=profile_id,
            display_name=str(identity["display_name"]),
            description=str(identity["description"]),
            visual_style_id=str(identity["visual_style_id"]),
            default_emotion="neutral",
            available_emotions=[],
            asset_version=str(identity["asset_version"]),
            asset_status="incomplete",
            active_profile=profile_id,
            assistant_state="idle",
            sprite_manifest_path=None,
            sprite_frame_counts={},
        )

    root = profile_asset_root(settings.avatar_assets_dir, profile_id)
    asset_status, _, _ = validate_profile_assets(settings.avatar_assets_dir, profile_id)
    fallback_emotion = identity["default_emotion"] if identity["default_emotion"] in emotions else emotions[0]
    frames = [
        AvatarFrame(
            emotion=emotion,
            label=emotion.replace("-", " ").title(),
            asset_path=(root / f"{emotion}.svg").as_posix(),
            svg=(root / f"{emotion}.svg").read_text(encoding="utf-8"),
        )
        for emotion in emotions
    ]
    return AvatarProfile(
        style=str(identity["visual_style_id"]),
        immutable_assets=profile_id == "mordecai",
        immutable_behavior=True,
        immutable_style=True,
        current_emotion=current_emotion if current_emotion in emotions else fallback_emotion,
        frames=frames,
        profile_id=profile_id,
        display_name=str(identity["display_name"]),
        description=str(identity["description"]),
        visual_style_id=str(identity["visual_style_id"]),
        default_emotion=fallback_emotion,
        available_emotions=emotions,
        asset_version=str(identity["asset_version"]),
        asset_status=asset_status,
        active_profile=profile_id,
        assistant_state="idle",
        sprite_manifest_path=(settings.avatar_assets_dir / "sprite-manifest.json").as_posix(),
        sprite_frame_counts=_sprite_frame_counts(settings.avatar_assets_dir),
    )


def classify_avatar_emotion(reply: str, actions: list[str]) -> str:
    lowered = reply.lower()
    emotion_scores = {
        "focus": 0,
        "concerned": 0,
        "intrigued": 0,
        "surprised": 0,
        "proud": 0,
        "sleep": 0,
        "unimpressed": 0,
        "thinking": 0,
        "wise-smirk": 0,
        "happy": 0,
        "laughing": 0,
    }
    if any(action in {"github-search", "fetch-url", "web-search"} for action in actions):
        emotion_scores["focus"] += 3
    emotion_scores["focus"] += sum(1 for token in ["analy", "inspect", "investigat", "scan", "examine", "review", "study"] if token in lowered)
    emotion_scores["concerned"] += sum(1 for token in ["warning", "blocked", "cannot", "failed", "denied", "forbidden", "error", "issue", "problem", "unavailable", "invalid"] if token in lowered)
    emotion_scores["intrigued"] += sum(1 for token in ["intrigued", "curious", "interesting", "noted", "fascinating", "remarkable"] if token in lowered)
    emotion_scores["surprised"] += sum(1 for token in ["surprised", "unexpected", "override acknowledged", "startling", "astonishing"] if token in lowered)
    emotion_scores["proud"] += sum(1 for token in ["proud", "excellent", "accomplished", "solid work", "well done", "success", "achieved"] if token in lowered)
    emotion_scores["sleep"] += sum(1 for token in ["sleep", "idle", "standby", "rest", "pause", "dormant"] if token in lowered)
    emotion_scores["unimpressed"] += sum(1 for token in ["unimpressed", "predictable", "ordinary", "routine", "mundane", "trivial"] if token in lowered)
    emotion_scores["thinking"] += sum(1 for token in ["think", "consider", "plan", "reason", "reflect", "understand", "analyze", "evaluate"] if token in lowered)
    emotion_scores["wise-smirk"] += sum(1 for token in ["wise", "steady", "stable", "calm", "measured", "prudent", "sage"] if token in lowered)
    emotion_scores["happy"] += sum(1 for token in ["glad", "good", "great", "done", "complete", "online", "ready", "happy", "running"] if token in lowered)
    emotion_scores["laughing"] += sum(1 for token in ["laugh", "humor", "amusing", "funny", "comic", "hilarious"] if token in lowered)
    max_score = max(emotion_scores.values())
    if max_score > 0:
        return next(emotion for emotion, score in emotion_scores.items() if score == max_score)
    return DEFAULT_AVATAR_EMOTION


def select_avatar_expression(
    *,
    assistant_state: str,
    result_status: str | None = None,
    reply: str = "",
    actions: list[str] | None = None,
) -> tuple[str, str]:
    actions = actions or []
    state = assistant_state if assistant_state in ASSISTANT_STATES else "idle"
    status = (result_status or "").lower()
    if state in {"error", "warning"} or status in {"failed", "blocked", "cancelled", "error"}:
        return "concerned", "critical-error-or-blocked-operation"
    if state in {"thinking", "working"}:
        return ("thinking" if state == "thinking" else "focus"), "active-tool-execution-or-investigation"
    if state == "success" or status in {"completed", "verified", "passed", "success"}:
        return "proud", "verified-successful-completion"
    if state in {"responding", "listening", "idle"}:
        conversational = classify_avatar_emotion(reply, actions)
        if conversational != "neutral":
            return conversational, "conversational-keyword-fallback"
        if state == "idle":
            return "sleep", "idle-standby"
        if state == "listening":
            return "neutral", "listening"
    return "neutral", "neutral-fallback"
