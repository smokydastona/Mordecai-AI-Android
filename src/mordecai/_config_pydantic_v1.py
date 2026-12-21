"""Pydantic v1 configuration model for mordecai personality settings.

This file contains the configuration schema for personality settings that
will be used throughout the system.
"""

from __future__ import annotations

from typing import List, Optional, Union
from pydantic import BaseModel, Field, validator


class PersonalitySettings(BaseModel):
    sass: int = Field(5, ge=0, le=10, description="Sass level (0-10)")
    sarcasm: int = Field(5, ge=0, le=10, description="Sarcasm level (0-10)")
    humour: int = Field(5, ge=0, le=10, description="Humor level (0-10)")
    warmth: int = Field(5, ge=0, le=10, description="Warmth level (0-10)")
    directness: int = Field(5, ge=0, le=10, description="Directness level (0-10)")
    formality: int = Field(5, ge=0, le=10, description="Formality level (0-10)")
    profanity: bool = Field(False, description="Enable profanity")
    profanity_intensity: str = Field("moderate", description="Profanity intensity level", regex="^(mild|moderate|strong|strongest)$")
    catchphrase_frequency: int = Field(3, ge=0, le=10, description="How often catchphrases appear (0-10)")
    response_length: str = Field("conversational", description="Response length", regex="^(concise|conversational|verbose)$")
    task_seriousness: str = Field("suppressed", description="How to suppress personality during serious tasks", regex="^(suppressed|moderate|strong)$")
    voice_expressiveness: str = Field("moderate", description="Voice expressiveness level", regex="^(minimal|moderate|animated)$")


class PersonalityProfile(BaseModel):
    display_name: str = Field(..., description="Display name of the profile")
    description: str = Field(..., description="Description of the profile")
    visual_style_id: str = Field(..., description="Visual style identifier")
    asset_version: str = Field(..., description="Asset version")
    default_emotion: str = Field(..., description="Default emotion")
    settings: PersonalitySettings = Field(..., description="Personality settings")


class PersonalityConfig(BaseModel):
    profiles: List[PersonalityProfile] = Field(..., description="List of personality profiles")
    default_profile: str = Field(..., description="Default profile name")
    current_mode: str = Field(..., description="Current personality mode")

    @validator("default_profile")
    def validate_default_profile(cls, v):
        if v not in ["mordecai", "morticia"]:
            raise ValueError(f"Invalid default profile: {v}")
        return v


class PersonalityMode(BaseModel):
    mode: str = Field(..., description="Personality mode name")
    description: str = Field(..., description="Description of the mode")
    default_profile: str = Field(..., description="Default profile for this mode")
    settings: PersonalitySettings = Field(..., description="Settings for this mode")


class PersonalityModeConfig(BaseModel):
    modes: List[PersonalityMode] = Field(..., description="List of personality modes")
    current_mode: str = Field(..., description="Currently active mode")
    current_profile: str = Field(..., description="Currently active profile")

    @validator("current_mode")
    def validate_current_mode(cls, v):
        if v not in ["casual", "smartass", "professional", "home_assistant", "coding", "serious", "quiet", "custom"]:
            raise ValueError(f"Invalid mode: {v}")
        return v

    @validator("current_profile")
    def validate_current_profile(cls, v):
        if v not in ["mordecai", "morticia"]:
            raise ValueError(f"Invalid profile: {v}")
        return v
