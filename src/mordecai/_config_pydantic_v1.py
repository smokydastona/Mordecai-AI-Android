"""Pydantic v1 configuration model for mordecai personality settings.

This file contains the configuration schema for personality settings that
will be used throughout the system, plus the shared :class:`Settings` API
that :mod:`mordecai.config` re-exports under pydantic v1.

The on-device Android/Termux environment ships pydantic 1.x (without
``pydantic-settings``), so this module mirrors the public
:class:`mordecai.config.Settings` surface using plain pydantic v1
:class:`BaseModel` so that ``from mordecai.config import Settings`` keeps
working on every supported interpreter.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, root_validator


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
    profiles: list[PersonalityProfile] = Field(..., description="List of personality profiles")
    default_profile: str = Field(..., description="Default profile name")
    current_mode: str = Field(..., description="Current personality mode")


class Settings(BaseModel):
    """Runtime settings, pydantic v1 implementation.

    Mirrors the pydantic v2 :class:`mordecai._config_pydantic_v2.Settings`
    surface so :mod:`mordecai.config` behaves identically on pydantic 1.x.
    Extra constructor arguments are ignored so callers on newer hosts can pass
    fields this v1 build does not model without failing.
    """

    class Config:
        extra = "ignore"

    app_name: str = "Mordecai"
    user_name: str = "Jarin"
    environment: str = "development"
    install_root: Optional[Path] = None
    workspace_dir: Optional[Path] = None
    data_dir: Optional[Path] = None
    state_dir: Optional[Path] = None
    log_dir: Optional[Path] = None
    cache_dir: Optional[Path] = None
    models_dir: Optional[Path] = None
    default_provider: str = "rule-based"
    local_model_timeout_seconds: float = 300.0
    local_model_max_output_tokens: int = 512
    max_cpu_percent: float = 85.0
    max_memory_mb: int = 768
    service_host: str = "127.0.0.1"
    service_port: int = 8000
    mode: str = "mode-a"
    enable_android_control: bool = False
    enable_mode_b: bool = False
    enable_home_automation: bool = False

    @root_validator(pre=False)
    def resolve_paths(cls, values):  # type: ignore[override]
        """Derive install/data/state/log/cache/models directories."""
        workspace_dir = values.get("workspace_dir")
        if workspace_dir is not None:
            workspace_dir = Path(workspace_dir).expanduser().resolve()
        else:
            workspace_dir = Path.cwd().resolve()
        workspace_dir.mkdir(parents=True, exist_ok=True)

        install_root = values.get("install_root")
        if install_root is not None:
            install_root = Path(install_root).expanduser().resolve()
        else:
            if workspace_dir.name == "backend":
                install_root = workspace_dir.parent.resolve()
            else:
                install_root = workspace_dir.resolve()

        data_dir = values.get("data_dir")
        if data_dir is not None:
            data_dir = Path(data_dir).expanduser().resolve()
        else:
            state_dir = values.get("state_dir")
            if state_dir is not None:
                state_dir = Path(state_dir).expanduser().resolve()
                data_dir = state_dir.parent if state_dir.name == "state" else state_dir
            elif workspace_dir.name == "backend":
                data_dir = install_root / "data"
            else:
                data_dir = workspace_dir / ".mordecai"

        state_dir = values.get("state_dir")
        if state_dir is not None:
            state_dir = Path(state_dir).expanduser().resolve()
        else:
            state_dir = data_dir / "state" if data_dir.name == "data" else data_dir

        def _default(field: Optional[Path], name: str) -> Path:
            if field is not None:
                return Path(field).expanduser().resolve()
            return data_dir / name

        values["install_root"] = install_root
        values["workspace_dir"] = workspace_dir
        values["data_dir"] = data_dir
        values["state_dir"] = state_dir
        values["log_dir"] = _default(values.get("log_dir"), "logs")
        values["cache_dir"] = _default(values.get("cache_dir"), "cache")
        values["models_dir"] = _default(values.get("models_dir"), "models")
        return values


def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance built from the environment."""
    return Settings()


def ensure_state_dirs(settings: Settings) -> None:
    """Create the runtime state directories for ``settings``."""
    for directory in (
        settings.data_dir,
        settings.state_dir,
        settings.log_dir,
        settings.cache_dir,
        settings.models_dir,
    ):
        if directory is not None:
            directory.mkdir(parents=True, exist_ok=True)
    backups = settings.state_dir / "backups"
    candidates = settings.state_dir / "candidates"
    backups.mkdir(parents=True, exist_ok=True)
    candidates.mkdir(parents=True, exist_ok=True)


__all__ = [
    "PersonalitySettings",
    "PersonalityProfile",
    "PersonalityConfig",
    "Settings",
    "get_settings",
    "ensure_state_dirs",
]
