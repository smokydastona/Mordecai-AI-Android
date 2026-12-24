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
from urllib.parse import urlparse

from pydantic import BaseModel, Field, root_validator

from mordecai.credentials import SECRET_SETTING_KEYS
from pydantic.version import VERSION as _PYDANTIC_VERSION

if _PYDANTIC_VERSION.startswith("1."):
    from pydantic import BaseSettings
else:
    from pydantic_settings import BaseSettings


class PersonalitySettings(BaseModel):
    sass: int = Field(5, ge=0, le=10, description="Sass level (0-10)")
    sarcasm: int = Field(5, ge=0, le=10, description="Sarcasm level (0-10)")
    humour: int = Field(5, ge=0, le=10, description="Humor level (0-10)")
    warmth: int = Field(5, ge=0, le=10, description="Warmth level (0-10)")
    directness: int = Field(5, ge=0, le=10, description="Directness level (0-10)")
    formality: int = Field(5, ge=0, le=10, description="Formality level (0-10)")
    profanity: bool = Field(False, description="Enable profanity")
    profanity_intensity: str = Field("moderate", description="Profanity intensity level", pattern="^(mild|moderate|strong|strongest)$")
    catchphrase_frequency: int = Field(3, ge=0, le=10, description="How often catchphrases appear (0-10)")
    response_length: str = Field("conversational", description="Response length", pattern="^(concise|conversational|verbose)$")
    task_seriousness: str = Field("suppressed", description="How to suppress personality during serious tasks", pattern="^(suppressed|moderate|strong)$")
    voice_expressiveness: str = Field("moderate", description="Voice expressiveness level", pattern="^(minimal|moderate|animated)$")


class PersonalityProfile(BaseModel):
    display_name: str = Field(..., description="Display name of the profile")
    description: str = Field(..., description="Description of the profile")
    visual_style_id: str = Field(..., description="Visual style identifier")
    asset_version: str = Field(..., description="Asset version")
    default_emotion: str = Field(..., description="Default emotion")
    settings: PersonalitySettings = Field(..., description="Personality settings")


class PersonalityMode(BaseModel):
    mode: str = Field(..., description="Mode name")
    description: str = Field(..., description="Mode description")
    default_profile: str = Field(..., description="Default profile for this mode")
    settings: PersonalitySettings = Field(..., description="Personality settings for this mode")


class PersonalityModeConfig(BaseModel):
    modes: list[PersonalityMode] = Field(..., description="List of personality modes")


class PersonalityConfig(BaseModel):
    profiles: list[PersonalityProfile] = Field(..., description="List of personality profiles")
    default_profile: str = Field(..., description="Default profile name")
    default_mode: str = Field(..., description="Default mode name")
    current_mode: str = Field(..., description="Current personality mode")
    modes: PersonalityModeConfig = Field(..., description="Modes configuration")


class Settings(BaseSettings):
    """Runtime settings, pydantic v1 implementation.

    Mirrors the pydantic v2 :class:`mordecai._config_pydantic_v2.Settings`
    surface so environment parsing and direct construction behave consistently
    on pydantic 1.x.
    """

    class Config:
        env_prefix = "MORDECAI_"
        case_sensitive = False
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
    home_automation_require_confirmation: bool = True
    enable_coding_writes: bool = False
    enable_coding_commands: bool = False
    enable_coding_paid_models: bool = False
    enable_daemon_mode: bool = False
    allow_git_push: bool = False
    auto_apply_improvements: bool = False
    max_log_entries: int = 500
    max_requests_per_minute: int = 30
    max_response_bytes: int = 10_000_000
    proxy_timeout_seconds: float = 20.0
    model_routing_preference: str = "automatic"
    selected_model_profile: Optional[str] = None
    openai_base_url: Optional[str] = None
    openai_api_key: Optional[str] = None
    openai_model: Optional[str] = None
    engineering_api_token: Optional[str] = None
    device_pairing_secret: Optional[str] = None
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: Optional[str] = None
    home_assistant_access_token: Optional[str] = None
    home_assistant_allowed_hosts: list[str] = Field(default_factory=list)
    philips_hue_application_key: Optional[str] = None
    philips_hue_allowed_hosts: list[str] = Field(default_factory=list)
    provider_custom_headers: dict[str, dict[str, str]] = Field(default_factory=dict)
    provider_proxy_urls: dict[str, str] = Field(default_factory=dict)
    provider_keys: dict[str, list[str]] = Field(default_factory=dict, repr=False)
    provider_fallback_order: list[str] = Field(default_factory=list)
    wake_words: list[str] = Field(default_factory=lambda: ["Mordecai", "Mori", "Cai"])
    allowed_android_packages: list[str] = Field(default_factory=lambda: ["com.termux", "ai.mordecai.shell"])
    allowed_domains: list[str] = Field(
        default_factory=lambda: [
            "api.duckduckgo.com",
            "api.github.com",
            "api.openai.com",
            "api.anthropic.com",
            "generativelanguage.googleapis.com",
            "openrouter.ai",
            "github.com",
            "hf.co",
            "huggingface.co",
            "cas-bridge.xethub.hf.co",
            "cdn-lfs.hf.co",
            "cdn-lfs-us-1.hf.co",
            "cdn-lfs-eu-1.hf.co",
            "pypi.org",
            "docs.python.org",
            "duckduckgo.com",
            "html.duckduckgo.com",
            "services.nvd.nist.gov",
            "api.osv.dev",
            "api.groq.com",
            "api.sambanova.ai",
            "api.cloudflare.com",
            "ai-gateway.kilo.ai",
            "api.axforge.ai",
            "gen.pollinations.ai",
            "api.clod.io",
            "oai.endpoints.kepler.ai.cloud.ovh.net",
            "inpherio.co.uk",
            "api.cohere.ai",
        ]
    )
    system_prompt_path: Optional[Path] = None
    avatar_assets_dir: Optional[Path] = None
    home_automation_mode: str = "both"
    home_assistant_base_url: Optional[str] = None
    home_assistant_allowed_entity_ids: list[str] = Field(default_factory=list)
    home_assistant_allowed_scene_ids: list[str] = Field(default_factory=list)
    philips_hue_bridge_url: Optional[str] = None
    philips_hue_allowed_light_ids: list[str] = Field(default_factory=list)
    philips_hue_allowed_scene_ids: list[str] = Field(default_factory=list)
    greenhouse_controller_base_url: str | None = None
    greenhouse_allowed_device_ids: list[str] = Field(default_factory=list)
    garden_hive_node_urls: list[str] = Field(default_factory=list)
    garden_hive_role: str = "standalone"
    garden_hive_allowed_task_types: list[str] = Field(default_factory=lambda: [
        "collect_telemetry", "health_check", "service_status", "diagnostics"
    ])

    def configured_home_automation_backends(self) -> tuple[str, ...]:
        if not self.enable_home_automation:
            return ()
        backends: list[str] = []
        if self.home_automation_mode in {"home-assistant", "both"} and self.home_assistant_base_url and self.home_assistant_access_token:
            backends.append("home-assistant")
        if self.home_automation_mode in {"philips-hue", "both"} and self.philips_hue_bridge_url and self.philips_hue_application_key:
            backends.append("philips-hue")
        return tuple(backends)

    def configured_home_automation_hosts(self) -> tuple[str, ...]:
        from urllib.parse import urlparse
        hosts: list[str] = []
        for url in (self.home_assistant_base_url, self.philips_hue_bridge_url):
            if not url:
                continue
            hostname = urlparse(url).hostname
            if hostname and hostname not in hosts:
                hosts.append(hostname)
        return tuple(hosts)

    @root_validator(pre=False, skip_on_failure=True)
    def resolve_paths(cls, values):  # type: ignore[override]
        """Derive install/data/state/log/cache/models directories."""
        greenhouse_urls = [values.get("greenhouse_controller_base_url"), *values.get("garden_hive_node_urls", [])]
        greenhouse_hosts = []
        for url in greenhouse_urls:
            if url:
                hostname = urlparse(str(url)).hostname
                if hostname and hostname not in greenhouse_hosts:
                    greenhouse_hosts.append(hostname)
        allowed_domains = list(values.get("allowed_domains") or [])
        for hostname in greenhouse_hosts:
            if hostname not in allowed_domains:
                allowed_domains.append(hostname)
        values["allowed_domains"] = allowed_domains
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
        system_prompt_path = values.get("system_prompt_path")
        values["system_prompt_path"] = (
            Path(system_prompt_path).expanduser().resolve()
            if system_prompt_path is not None
            else workspace_dir / "prompts" / "system_prompt.txt"
        )
        avatar_assets_dir = values.get("avatar_assets_dir")
        repo_avatar_assets_dir = Path(__file__).resolve().parents[2] / "assets" / "avatar"
        values["avatar_assets_dir"] = (
            Path(avatar_assets_dir).expanduser().resolve()
            if avatar_assets_dir is not None
            else (
                workspace_dir / "assets" / "avatar"
                if (workspace_dir / "assets" / "avatar").exists()
                else repo_avatar_assets_dir
            )
        )
        return values

    def __repr__(self) -> str:
        # Redact secret settings from repr to avoid leaking credentials.
        attrs = {}
        for field in self.__fields__.values():
            if field.name in SECRET_SETTING_KEYS:
                attrs[field.name] = "[REDACTED]"
            else:
                attrs[field.name] = getattr(self, field.name)
        return f"{self.__class__.__name__}({', '.join(f'{k}={v!r}' for k, v in attrs.items())})"


@lru_cache(maxsize=1)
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
    "PersonalityMode",
    "PersonalityModeConfig",
    "Settings",
    "get_settings",
    "ensure_state_dirs",
]
