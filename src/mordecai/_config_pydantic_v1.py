from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse

from pydantic import BaseSettings, Field, root_validator


class Settings(BaseSettings):
    class Config:
        env_prefix = "MORDECAI_"
        env_file = ".env"
        extra = "ignore"

    app_name: str = "Mordecai"
    user_name: str = "Jarin"
    environment: str = "development"
    install_root: str = ""
    workspace_dir: str = ""
    data_dir: str = ""
    state_dir: str = ""
    log_dir: str = ""
    cache_dir: str = ""
    models_dir: str = ""
    avatar_assets_dir: str = ""
    default_provider: str = "rule-based"
    openai_base_url: str = ""
    openai_api_key: str = Field(default="", repr=False)
    openai_model: str = ""
    provider_keys: Dict[str, Any] = {}
    provider_fallback_order: List[str] = []
    provider_proxy_urls: Dict[str, str] = {}
    provider_custom_headers: Dict[str, Dict[str, str]] = {}
    wake_words: List[str] = ["Mordecai", "Mori", "Cai"]
    allowed_android_packages: List[str] = ["com.termux", "ai.mordecai.shell"]
    max_requests_per_minute: int = 30
    max_cpu_percent: float = 85.0
    max_memory_mb: int = 768
    max_log_entries: int = 500
    proxy_timeout_seconds: float = 20.0
    max_response_bytes: int = 10_000_000
    local_model_timeout_seconds: float = 300.0
    local_model_max_output_tokens: int = 512
    service_host: str = "127.0.0.1"
    service_port: int = 8000
    mode: str = "mode-a"
    enable_android_control: bool = False
    enable_mode_b: bool = False
    enable_home_automation: bool = False
    enable_advanced_self_improvement: bool = False
    enable_daemon_mode: bool = False
    allow_git_push: bool = False
    auto_apply_improvements: bool = False
    enable_coding_writes: bool = False
    enable_coding_commands: bool = False
    enable_coding_paid_models: bool = False
    engineering_api_token: str = Field(default="", repr=False)
    device_pairing_secret: str = Field(default="", repr=False)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = ""
    model_routing_preference: str = "automatic"
    selected_model_profile: str = ""
    home_automation_mode: str = "both"
    home_automation_require_confirmation: bool = True
    home_automation_timeout_seconds: float = 10.0
    home_assistant_base_url: str = ""
    home_assistant_access_token: str = Field(default="", repr=False)
    home_assistant_allowed_hosts: List[str] = []
    home_assistant_allowed_entity_ids: List[str] = []
    home_assistant_allowed_scene_ids: List[str] = []
    philips_hue_bridge_url: str = ""
    philips_hue_application_key: str = Field(default="", repr=False)
    philips_hue_allowed_hosts: List[str] = []
    philips_hue_allowed_light_ids: List[str] = []
    philips_hue_allowed_scene_ids: List[str] = []
    system_prompt_path: str = ""
    allowed_domains: List[str] = [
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

    @root_validator(pre=True, allow_reuse=True)
    def _coerce_path_fields_to_str(cls, values):
        """Pydantic v1 does not coerce pathlib.Path to str for ``str`` fields.

        Tests (and callers) routinely pass ``pathlib.Path`` objects for directory
        fields. Coerce them up front so field validation succeeds and downstream
        ``resolve_paths`` receives plain strings.
        """
        path_fields = (
            "workspace_dir",
            "state_dir",
            "data_dir",
            "log_dir",
            "cache_dir",
            "models_dir",
            "avatar_assets_dir",
            "system_prompt_path",
            "install_root",
        )
        for field in path_fields:
            value = values.get(field)
            if isinstance(value, Path):
                values[field] = str(value)
        return values

    @root_validator(allow_reuse=True)
    def resolve_paths(cls, values):
        values["home_automation_mode"] = cls._normalize_home_automation_mode(values.get("home_automation_mode", "both"))
        if values.get("model_routing_preference") not in {"local-only", "free", "user-selected", "cloud-permitted", "automatic"}:
            values["model_routing_preference"] = "automatic"
        values["home_assistant_base_url"] = cls._normalize_url(values.get("home_assistant_base_url"))
        values["philips_hue_bridge_url"] = cls._normalize_url(values.get("philips_hue_bridge_url"))
        values["home_assistant_allowed_hosts"] = cls._normalize_host_list(values.get("home_assistant_allowed_hosts", []))
        values["philips_hue_allowed_hosts"] = cls._normalize_host_list(values.get("philips_hue_allowed_hosts", []))
        values["home_assistant_allowed_entity_ids"] = cls._normalize_identifier_list(values.get("home_assistant_allowed_entity_ids", []))
        values["home_assistant_allowed_scene_ids"] = cls._normalize_identifier_list(values.get("home_assistant_allowed_scene_ids", []))
        values["philips_hue_allowed_light_ids"] = cls._normalize_identifier_list(values.get("philips_hue_allowed_light_ids", []))
        values["philips_hue_allowed_scene_ids"] = cls._normalize_identifier_list(values.get("philips_hue_allowed_scene_ids", []))
        values["allowed_domains"] = cls._merge_allowed_domains(
            values.get("allowed_domains", []),
            values["home_assistant_allowed_hosts"],
            values["philips_hue_allowed_hosts"],
        )
        workspace_dir_str = values.get("workspace_dir")
        workspace_dir = cls._normalize_path(workspace_dir_str) if workspace_dir_str else Path.cwd().resolve()
        workspace_dir.mkdir(parents=True, exist_ok=True)
        install_root_str = values.get("install_root")
        install_root = cls._normalize_path(install_root_str) if install_root_str else cls._default_install_root(workspace_dir)

        data_dir_str = values.get("data_dir")
        state_dir_str = values.get("state_dir")
        if data_dir_str:
            data_dir = cls._normalize_path(data_dir_str)
        elif state_dir_str:
            state_dir_hint = cls._normalize_path(state_dir_str)
            data_dir = state_dir_hint.parent if state_dir_hint.name == "state" else state_dir_hint
        elif workspace_dir.name == "backend":
            data_dir = install_root / "data"
        else:
            data_dir = workspace_dir / ".mordecai"

        if state_dir_str:
            state_dir = cls._normalize_path(state_dir_str)
        else:
            state_dir = data_dir / "state" if data_dir.name == "data" else data_dir

        values["install_root"] = install_root
        values["workspace_dir"] = workspace_dir
        values["data_dir"] = data_dir
        values["state_dir"] = state_dir
        log_dir_str = values.get("log_dir")
        values["log_dir"] = cls._normalize_path(log_dir_str) if log_dir_str else data_dir / "logs"
        cache_dir_str = values.get("cache_dir")
        values["cache_dir"] = cls._normalize_path(cache_dir_str) if cache_dir_str else data_dir / "cache"
        models_dir_str = values.get("models_dir")
        values["models_dir"] = cls._normalize_path(models_dir_str) if models_dir_str else data_dir / "models"
        system_prompt_path_str = values.get("system_prompt_path")
        values["system_prompt_path"] = (
            cls._normalize_path(system_prompt_path_str)
            if system_prompt_path_str
            else workspace_dir / "prompts" / "system_prompt.txt"
        )
        default_avatar_assets_dir = workspace_dir / "assets" / "avatar"
        repo_avatar_assets_dir = Path(__file__).resolve().parents[2] / "assets" / "avatar"
        avatar_assets_dir_str = values.get("avatar_assets_dir")
        values["avatar_assets_dir"] = (
            cls._normalize_path(avatar_assets_dir_str)
            if avatar_assets_dir_str
            else (default_avatar_assets_dir if default_avatar_assets_dir.exists() else repo_avatar_assets_dir)
        )
        return values

    @staticmethod
    def _normalize_path(path: Union[str, Path, None]) -> Path:
        return Path(path).expanduser().resolve()

    @staticmethod
    def _normalize_url(url: Union[str, None]) -> Union[str, None]:
        if url is None:
            return None
        normalized = url.strip().rstrip("/")
        return normalized or None

    @staticmethod
    def _normalize_host_list(hosts: list[str]) -> list[str]:
        normalized: list[str] = []
        for host in hosts:
            value = host.strip().lower()
            if value and value not in normalized:
                normalized.append(value)
        return normalized

    @staticmethod
    def _normalize_identifier_list(values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in values:
            cleaned = value.strip()
            if cleaned and cleaned not in normalized:
                normalized.append(cleaned)
        return normalized

    @staticmethod
    def _normalize_home_automation_mode(mode: str) -> str:
        normalized = mode.strip().lower()
        allowed = {"home-assistant", "philips-hue", "both"}
        if normalized not in allowed:
            raise ValueError(f"Unsupported home automation mode: {mode}")
        return normalized

    @staticmethod
    def _merge_allowed_domains(existing: list[str], *host_lists: list[str]) -> list[str]:
        merged: list[str] = []
        for entry in existing:
            normalized = entry.strip().lower()
            if normalized and normalized not in merged:
                merged.append(normalized)
        for host_list in host_lists:
            for host in host_list:
                normalized = host.strip().lower()
                if normalized and normalized not in merged:
                    merged.append(normalized)
        return merged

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
        hosts: list[str] = []
        for url in (self.home_assistant_base_url, self.philips_hue_bridge_url):
            if not url:
                continue
            hostname = urlparse(url).hostname
            if hostname and hostname not in hosts:
                hosts.append(hostname)
        return tuple(hosts)

    @staticmethod
    def _default_install_root(workspace_dir: Path) -> Path:
        if workspace_dir.name == "backend":
            return workspace_dir.parent.resolve()
        return workspace_dir.resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    from mordecai.credentials import (
        FernetCredentialStore,
        migrate_settings_secrets,
        strip_legacy_secret_lines,
    )

    credential_store = FernetCredentialStore(settings.data_dir)
    migrate_settings_secrets(settings, credential_store)
    strip_legacy_secret_lines(
        Path(".env").resolve(),
        {
            "MORDECAI_OPENAI_API_KEY",
            "MORDECAI_ENGINEERING_API_TOKEN",
            "MORDECAI_DEVICE_PAIRING_SECRET",
            "MORDECAI_HOME_ASSISTANT_ACCESS_TOKEN",
            "MORDECAI_PHILIPS_HUE_APPLICATION_KEY",
            "MORDECAI_PROVIDER_KEYS",
            "MORDECAI_PROVIDER_CUSTOM_HEADERS",
        },
    )
    return settings


def ensure_state_dirs(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    (settings.state_dir / "backups").mkdir(parents=True, exist_ok=True)
    (settings.state_dir / "candidates").mkdir(parents=True, exist_ok=True)
