"""Personality and voice configuration service for Mordecai.

This module handles personality configuration, mode selection, and
personality-aware voice generation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Union

from mordecai._config_pydantic_v1 import (
    PersonalityConfig,
    PersonalityMode,
    PersonalityModeConfig,
    PersonalityMode,
    PersonalityModeConfig,
    PersonalityProfile,
    PersonalityProfile,
    PersonalitySettings,
    PersonalitySettings,
)


@dataclass
class PersonalityContext:
    profile: PersonalityProfile
    mode: PersonalityMode
    settings: PersonalitySettings
    vocabulary: Dict[str, bool]  # term -> enabled
    mode_config: Optional[ModeConfig] = None


class PersonalityManager:
    """Manages personality configuration and mode selection."""

    def __init__(self, config: PersonalityConfig) -> None:
        self.config = config
        self._current_profile: Optional[str] = None
        self._current_mode: Optional[str] = None
        self._context_cache: Dict[str, PersonalityContext] = {}

    def get_profile(self, profile_name: str) -> PersonalityProfile:
        for profile in self.config.profiles:
            if profile.display_name == profile_name:
                return profile
        raise ValueError(f"Profile '{profile_name}' not found")

    def get_mode(self, mode_name: str) -> PersonalityMode:
        for mode in self.config.modes:
            if mode.mode == mode_name:
                return mode
        raise ValueError(f"Mode '{mode_name}' not found")

    def get_current_context(self) -> PersonalityContext:
        profile_name = self._current_profile or self.config.default_profile
        mode_name = self._current_mode or self.config.default_mode
        profile = self.get_profile(profile_name)
        mode = self.get_mode(mode_name)
        settings = PersonalitySettings(**profile.settings.dict())
        # In a real implementation, this would be dynamically generated
        # based on mode and profile settings
        vocabulary = {}  # Would be populated from profile settings
        mode_config = next((m for m in self.config.modes if m.mode == mode_name), None)
        return PersonalityContext(
            profile=profile,
            mode=mode,
            settings=settings,
            vocabulary=vocabulary,
            mode_config=mode_config,
        )

    def get_current_profile(self) -> str:
        return self._current_profile or self.config.default_profile

    def get_current_mode(self) -> str:
        return self._current_mode or self.config.default_mode

    def set_current_profile(self, profile_name: str) -> None:
        self._current_profile = profile_name

    def set_current_mode(self, mode_name: str) -> None:
        self._current_mode = mode_name

    def get_current_context(self) -> PersonalityContext:
        profile_name = self._current_profile or self.config.default_profile
        mode_name = self._current_mode or self.config.default_mode
        profile = self.get_profile(profile_name)
        mode = self.get_mode(mode_name)
        settings = PersonalitySettings(**profile.settings.dict())
        vocabulary = {}  # Would be populated from profile settings
        mode_config = next((m for m in self.config.modes if m.mode == mode_name), None)
        return PersonalityContext(
            profile=profile,
            mode=mode,
            settings=settings,
            vocabulary=vocabulary,
            mode_config=mode_config,
        )

    def get_current_profile(self) -> str:
        return self._current_profile or self.config.default_profile

    def get_current_mode(self) -> str:
        return self._current_mode or self.config.default_mode

    def set_current_profile(self, profile_name: str) -> None:
        self._current_profile = profile_name

    def set_current_mode(self, mode_name: str) -> None:
        self._current_mode = mode_name

    def get_current_context(self) -> PersonalityContext:
        profile_name = self._current_profile or self.config.default_profile
        mode_name = self._current_mode or self.config.default_mode
        profile = self.get_profile(profile_name)
        mode = self.get_mode(mode_name)
        settings = PersonalitySettings(**profile.settings.dict())
        vocabulary = {}  # Would be populated from profile settings
        mode_config = next((m for m in self.config.modes if m.mode == mode_name), None)
        return PersonalityContext(
            profile=profile,
            mode=mode,
            settings=settings,
            vocabulary=vocabulary,
            mode_config=mode_config,
        )

    def get_current_profile(self) -> str:
        return self._current_profile or self.config.default_profile

    def get_current_mode(self) -> str:
        return self._current_mode or self.config.default_mode

    def set_current_profile(self, profile_name: str) -> None:
        self._current_profile = profile_name

    def set_current_mode(self, mode_name: str) -> None:
        self._current_mode = mode_name

    def get_current_context(self) -> PersonalityContext:
        profile_name = self._current_profile or self.config.default_profile
        mode_name = self._current_mode or self.config.default_mode
        profile = self.get_profile(profile_name)
        mode = self.get_mode(mode_name)
        settings = PersonalitySettings(**profile.settings.dict())
        vocabulary = {}  # Would be populated from profile settings
        mode_config = next((m for m in self.config.modes if m.mode == mode_name), None)
        return PersonalityContext(
            profile=profile,
            mode=mode,
            settings=settings,
            vocabulary=vocabulary,
            mode_config=mode_config,
        )

    def get_current_profile(self) -> str:
        return self._current_profile or self.config.default_profile

    def get_current_mode(self) -> str:
        return self._current_mode or self.config.default_mode

    def get_profiles(self) -> List[PersonalityProfile]:
        return self.config.profiles

    def get_modes(self) -> List[PersonalityMode]:
        return self.config.modes


# Example predefined modes
DEFAULT_MODES = [
    PersonalityMode(
        mode="casual",
        description="Casual and conversational",
        default_profile="mordecai",
        settings=PersonalitySettings(
            sass=3, sarcasm=2, humour=4, warmth=7, directness=4, formality=2,
            profanity=False, profanity_intensity="mild", catchphrase_frequency=2,
            response_length="conversational", task_seriousness="suppressed",
            voice_expressiveness="moderate"
        ),
    ),
    PersonalityMode(
        mode="smartass",
        description="High sass and sarcasm",
        default_profile="morticia",
        settings=PersonalitySettings(
            sass=8, sarcasm=8, humour=7, warmth=4, directness=6, formality=2,
            profanity=True, profanity_intensity="strong", catchphrase_frequency=6,
            response_length="conversational", task_seriousness="suppressed",
            voice_expressiveness="animated"
        ),
    ),
    PersonalityMode(
        mode="professional",
        description="Minimal humor, focused",
        default_profile="morticia",
        settings=PersonalitySettings(
            sass=2, sarcasm=3, humour=1, warmth=5, directness=7, formality=8,
            profanity=False, profanity_intensity="mild", catchphrase_frequency=1,
            response_length="concise", task_seriousness="strong", voice_expressiveness="minimal"
        ),
    ),
    PersonalityMode(
        mode="home_assistant",
        description="Home assistant mode",
        default_profile="morticia",
        settings=PersonalitySettings(
            sass=3, sarcasm=4, humour=3, warmth=6, directness=5, formality=5,
            profanity=False, profanity_intensity="mild", catchphrase_frequency=3,
            response_length="conversational", task_seriousness="moderate", voice_expressiveness="moderate"
        ),
    ),
    PersonalityMode(
        mode="coding",
        description="Coding focused mode",
        default_profile="mordecai",
        settings=PersonalitySettings(
            sass=2, sarcasm=3, humour=2, warmth=5, directness=7, formality=6,
            profanity=False, profanity_intensity="mild", catchphrase_frequency=2,
            response_length="concise", task_seriousness="strong", voice_expressiveness="minimal"
        ),
    ),
    PersonalityMode(
        mode="serious",
        description="Serious and focused",
        default_profile="morticia",
        settings=PersonalitySettings(
            sass=1, sarcasm=2, humour=1, warmth=4, directness=8, formality=9,
            profanity=False, profanity_intensity="mild", catchphrase_frequency=0,
            response_length="concise", task_seriousness="strong", voice_expressiveness="minimal"
        ),
    ),
    PersonalityMode(
        mode="quiet",
        description="Minimal verbal commentary",
        default_profile="morticia",
        settings=PersonalitySettings(
            sass=1, sarcasm=1, humour=1, warmth=3, directness=6, formality=7,
            profanity=False, profanity_intensity="mild", catchphrase_frequency=0,
            response_length="concise", task_seriousness="strong", voice_expressiveness="minimal"
        ),
    ),
]

def get_default_modes() -> list[PersonalityMode]:
    return DEFAULT_MODES


def get_mode_by_name(mode_name: str) -> Optional[PersonalityMode]:
    for mode in DEFAULT_MODES:
        if mode.mode == mode_name:
            return mode
    return None
