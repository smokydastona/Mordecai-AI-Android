from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from mordecai.config import ensure_state_dirs, get_settings


from enum import Enum


class ModelFamily(str, Enum):
    """Official Mordecai model family identifiers."""
    LUMINA = "mordecai-lumina"
    OMNIS = "mordecai-omnis"
    CAELUM = "mordecai-caelum"
    SPECTRUM = "mordecai-spectrum"
    NEURALIS = "mordecai-neuralis"


class AcceptanceStatus(str, Enum):
    """Model acceptance lifecycle states."""
    CONFIGURED = "configured"
    INSTALLED = "installed"
    EXECUTABLE = "executable"
    INFERENCE_TESTED = "inference_tested"
    PRODUCTION_ACCEPTED = "production_accepted"


class ModelCapability(str, Enum):
    """Standardized capability tags."""
    CHAT = "chat"
    CODING = "coding"
    REASONING = "reasoning"
    TOOL_USE = "tool_use"
    VISION = "vision"
    STT = "stt"
    TTS = "tts"
    AGENTIC = "agentic"
    DISTRIBUTED = "distributed"


class ModelLicense(str, Enum):
    """Known license categories for base models."""
    APACHE_2_0 = "apache-2.0"
    QWEN_RESEARCH = "qwen-research"
    MIT = "mit"
    CUSTOM = "custom"
    UNKNOWN = "unknown"


@dataclass(slots=True)
class ModelProfile:
    name: str
    provider: str
    modality: str
    command: str
    context_window: int
    enabled: bool = True
    model_path: str | None = None
    prompt_format: str | None = None
    catalog_slug: str | None = None
    runtime_fit: str | None = None
    integration_tier: str | None = None
    install_asset_ids: list[str] | None = None
    version: str | None = None
    installed_at: str | None = None
    checksum_sha256: str | None = None

    # Model family contract fields
    family_id: ModelFamily | None = None
    alias_for: str | None = None
    acceptance_status: AcceptanceStatus = AcceptanceStatus.CONFIGURED
    capabilities: tuple[ModelCapability, ...] = ()
    license: ModelLicense = ModelLicense.UNKNOWN
    base_model: str | None = None
    parameter_count: str | None = None
    quantization: str | None = None
    hardware_requirements: dict[str, object] | None = None
    notes: str | None = None


class LocalModelRegistry:
    def __init__(self, registry_path: Path | None = None) -> None:
        settings = get_settings()
        ensure_state_dirs(settings)
        self.registry_path = registry_path or settings.state_dir / "local_models.json"

    def load(self) -> list[ModelProfile]:
        if not self.registry_path.exists():
            profiles = self.default_profiles()
            self.save(profiles)
            return profiles
        payload = json.loads(self.registry_path.read_text(encoding="utf-8"))
        profiles = [self._deserialize_profile(item) for item in payload]
        # Upgrade path: refresh missing alias/capability metadata on legacy
        # profiles and append any new default profiles.
        defaults_map: dict[str, ModelProfile] = {}
        for default in self.default_profiles():
            name_key = default.name.value if hasattr(default.name, "value") else default.name
            defaults_map[name_key] = default
        refreshed: list[ModelProfile] = []
        for profile in profiles:
            default = defaults_map.get(profile.name)
            if default is not None:
                # Fill in fields introduced after this profile was first persisted.
                if profile.alias_for is None and default.alias_for is not None:
                    profile.alias_for = default.alias_for
                if not profile.capabilities and default.capabilities:
                    profile.capabilities = default.capabilities
                if profile.license is ModelLicense.UNKNOWN and default.license is not ModelLicense.UNKNOWN:
                    profile.license = default.license
                if profile.family_id is None and default.family_id is not None:
                    profile.family_id = default.family_id
                if profile.base_model is None and default.base_model is not None:
                    profile.base_model = default.base_model
                if profile.parameter_count is None and default.parameter_count is not None:
                    profile.parameter_count = default.parameter_count
                if profile.quantization is None and default.quantization is not None:
                    profile.quantization = default.quantization
                if profile.hardware_requirements is None and default.hardware_requirements is not None:
                    profile.hardware_requirements = default.hardware_requirements
                if profile.notes is None and default.notes is not None:
                    profile.notes = default.notes
            refreshed.append(profile)
        # Append any default profile that is not present.
        existing_names = {profile.name for profile in refreshed}
        for default in self.default_profiles():
            name_key = default.name.value if hasattr(default.name, "value") else default.name
            if name_key not in existing_names:
                refreshed.append(default)
        self.save(refreshed)
        return refreshed

    def save(self, profiles: list[ModelProfile]) -> None:
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [self._serialize_profile(profile) for profile in profiles]
        self.registry_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @staticmethod
    def _serialize_profile(profile: ModelProfile) -> dict:
        data = asdict(profile)
        # Convert enums to plain string values so JSON can serialize them.
        family_id = data.get("family_id")
        if isinstance(family_id, ModelFamily):
            data["family_id"] = family_id.value
        acceptance_status = data.get("acceptance_status")
        if isinstance(acceptance_status, AcceptanceStatus):
            data["acceptance_status"] = acceptance_status.value
        license_value = data.get("license")
        if isinstance(license_value, ModelLicense):
            data["license"] = license_value.value
        alias_for = data.get("alias_for")
        if isinstance(alias_for, ModelFamily):
            data["alias_for"] = alias_for.value
        caps = data.get("capabilities")
        if isinstance(caps, tuple):
            data["capabilities"] = [
                cap.value if isinstance(cap, ModelCapability) else cap
                for cap in caps
            ]
        return data

    @staticmethod
    def _deserialize_profile(item: dict) -> ModelProfile:
        data = dict(item)
        family_id = data.pop("family_id", None)
        if family_id is not None:
            if not isinstance(family_id, ModelFamily):
                family_id = ModelFamily(family_id)
            data["family_id"] = family_id
        acceptance_status = data.pop("acceptance_status", None)
        if acceptance_status is not None:
            if not isinstance(acceptance_status, AcceptanceStatus):
                acceptance_status = AcceptanceStatus(acceptance_status)
            data["acceptance_status"] = acceptance_status
        license_value = data.pop("license", None)
        if license_value is not None:
            if not isinstance(license_value, ModelLicense):
                license_value = ModelLicense(license_value)
            data["license"] = license_value
        caps = data.pop("capabilities", None)
        if caps is not None:
            if not isinstance(caps, tuple):
                caps = tuple(caps)
            data["capabilities"] = tuple(
                cap if isinstance(cap, ModelCapability) else ModelCapability(cap)
                for cap in caps
            )
        alias_for = data.pop("alias_for", None)
        if alias_for is not None and not isinstance(alias_for, ModelFamily):
            # alias_for may be a string name or a ModelFamily value
            try:
                alias_for = ModelFamily(alias_for)
            except ValueError:
                pass
        if alias_for is not None:
            data["alias_for"] = alias_for
        return ModelProfile(**data)

    def mark_installed(
        self,
        name: str,
        version: str | None = None,
        checksum_sha256: str | None = None,
    ) -> ModelProfile:
        profiles = self.load()
        for profile in profiles:
            if profile.name == name:
                profile.version = version
                profile.installed_at = datetime.now(tz=UTC).isoformat()
                profile.checksum_sha256 = checksum_sha256
                self.save(profiles)
                return profile
        raise KeyError(f"Unknown model profile '{name}'")

    def installed_models(self) -> list[ModelProfile]:
        return [p for p in self.load() if p.version is not None]

    def get(self, name: str) -> ModelProfile:
        """Resolve a profile by name, following alias_for chains with cycle protection."""
        name_value = name.value if isinstance(name, ModelFamily) else str(name)
        seen: set[str] = set()
        current: str | None = name_value
        while current is not None:
            if current in seen:
                raise KeyError(f"Alias cycle detected at '{current}'")
            seen.add(current)
            profile = next((p for p in self.load() if str(p.name) == current), None)
            if profile is None:
                raise KeyError(f"Unknown model profile '{name}'")
            if profile.alias_for is None:
                return profile
            current = profile.alias_for.value if isinstance(profile.alias_for, ModelFamily) else str(profile.alias_for)
        raise KeyError(f"Unknown model profile '{name}'")

    @staticmethod
    def default_profiles() -> list[ModelProfile]:
        return [
            ModelProfile(
                name=ModelFamily.LUMINA,
                provider="llama.cpp",
                modality="chat",
                command="llama-cli -m Qwen3-1.7B-Instruct-Q4_K_M.gguf -c 8192",
                context_window=8192,
                model_path="Qwen3-1.7B-Instruct-Q4_K_M.gguf",
                prompt_format="chatml",
                catalog_slug="qwen3-1.7b",
                runtime_fit="phone",
                integration_tier="managed",
                capabilities=(ModelCapability.CHAT, ModelCapability.REASONING, ModelCapability.TOOL_USE),
                license=ModelLicense.APACHE_2_0,
                base_model="Qwen/Qwen3-1.7B-Instruct",
                parameter_count="1.7B",
                quantization="Q4_K_M",
                hardware_requirements={"min_ram_mb": 2048, "min_disk_mb": 1024, "gpu": False},
                notes="Lightweight intelligence for older phones, conversation, commands, and automation.",
                install_asset_ids=["qwen3-1.7b-instruct-q4km"],
            ),
            ModelProfile(
                name=ModelFamily.OMNIS,
                provider="llama.cpp",
                modality="chat",
                command="llama-cli -m Qwen3-4B-Instruct-Q4_K_M.gguf -c 16384",
                context_window=16384,
                model_path="Qwen3-4B-Instruct-Q4_K_M.gguf",
                prompt_format="chatml",
                catalog_slug="qwen3-4b",
                runtime_fit="phone",
                integration_tier="managed",
                capabilities=(ModelCapability.CHAT, ModelCapability.REASONING, ModelCapability.TOOL_USE, ModelCapability.CODING, ModelCapability.AGENTIC),
                license=ModelLicense.APACHE_2_0,
                base_model="Qwen/Qwen3-4B-Instruct",
                parameter_count="4B",
                quantization="Q4_K_M",
                hardware_requirements={"min_ram_mb": 4096, "min_disk_mb": 4096, "gpu": False},
                notes="General-purpose intelligence, reasoning, tool orchestration.",
                install_asset_ids=["qwen3-4b-instruct-q4km"],
            ),
            ModelProfile(
                name=ModelFamily.CAELUM,
                provider="llama.cpp",
                modality="chat",
                command="llama-cli -m Mordecai-Caelum-Q4_K_M.gguf -c 32768",
                context_window=32768,
                model_path="Mordecai-Caelum-Q4_K_M.gguf",
                prompt_format="chatml",
                catalog_slug="mordecai-caelum",
                runtime_fit="mini_pc",
                integration_tier="managed",
                capabilities=(ModelCapability.CHAT, ModelCapability.CODING, ModelCapability.REASONING, ModelCapability.TOOL_USE, ModelCapability.AGENTIC),
                license=ModelLicense.APACHE_2_0,
                base_model="Qwen/Qwen3-4B-Instruct",
                parameter_count="7B",
                quantization="Q4_K_M",
                hardware_requirements={"min_ram_mb": 8192, "min_disk_mb": 16384, "gpu": True},
                notes="Advanced coding, debugging, software engineering (specialized adapter).",
                install_asset_ids=["mordecai-caelum-q4km"],
            ),
            ModelProfile(
                name=ModelFamily.SPECTRUM,
                provider="llama.cpp",
                modality="chat",
                command="llama-cli -m Qwen3.5-4B-Q4_K_M.gguf -c 32768",
                context_window=32768,
                model_path="Qwen3.5-4B-Q4_K_M.gguf",
                prompt_format="chatml",
                catalog_slug="qwen3.5-4b",
                runtime_fit="mini_pc",
                integration_tier="managed",
                capabilities=(ModelCapability.CHAT, ModelCapability.REASONING, ModelCapability.TOOL_USE, ModelCapability.VISION),
                license=ModelLicense.APACHE_2_0,
                base_model="Qwen/Qwen3.5-4B",
                parameter_count="4B",
                quantization="Q4_K_M",
                hardware_requirements={"min_ram_mb": 8192, "min_disk_mb": 8192, "gpu": True},
                notes="Multimodal intelligence, image recognition, screen analysis.",
                install_asset_ids=["qwen3.5-4b-q4km"],
            ),
            ModelProfile(
                name=ModelFamily.NEURALIS,
                provider="openai-compatible",
                modality="chat",
                command="python -m mordecai_core.agent --interactive",
                context_window=32768,
                prompt_format="chat-completions",
                catalog_slug="openai-compatible",
                runtime_fit="cloud",
                integration_tier="managed",
                capabilities=(ModelCapability.CHAT, ModelCapability.REASONING, ModelCapability.TOOL_USE, ModelCapability.AGENTIC, ModelCapability.DISTRIBUTED),
                license=ModelLicense.UNKNOWN,
                base_model=None,
                parameter_count=None,
                quantization=None,
                hardware_requirements={"min_ram_mb": 0, "min_disk_mb": 0, "gpu": False},
                notes="Advanced intelligence, cloud inference, complex workloads via configurable provider.",
                install_asset_ids=None,
            ),
            # Backward-compatible aliases retained from earlier profiles
            ModelProfile(
                name="mordecai-cloud",
                provider="openai-compatible",
                modality="chat",
                command="python -m mordecai_core.agent --interactive",
                context_window=8192,
                prompt_format="chat-completions",
                alias_for=ModelFamily.NEURALIS,
            ),
            ModelProfile(
                name="ollama-local",
                provider="ollama",
                modality="chat",
                command="ollama run llama3.1",
                context_window=8192,
            ),
            ModelProfile(
                name="llama.cpp-qwen2.5-3b",
                provider="llama.cpp",
                modality="chat",
                command="llama-cli -m Qwen2.5-3B-Instruct-Q4_K_M.gguf -c 8192",
                context_window=8192,
                model_path="Qwen2.5-3B-Instruct-Q4_K_M.gguf",
                prompt_format="chatml",
                alias_for=ModelFamily.OMNIS,
                capabilities=(ModelCapability.CHAT, ModelCapability.REASONING, ModelCapability.TOOL_USE),
                license=ModelLicense.QWEN_RESEARCH,
                base_model="Qwen/Qwen2.5-3B-Instruct",
                parameter_count="3B",
                quantization="Q4_K_M",
                hardware_requirements={"min_ram_mb": 4096, "min_disk_mb": 4096, "gpu": False},
                notes="Legacy alias for Mordecai Omnis (Qwen2.5-3B base). Base model license is qwen-research, not Apache 2.0.",
                install_asset_ids=["qwen2.5-3b-instruct-q4km"],
            ),
            ModelProfile(
                name="llamafile-gemma-3-1b",
                provider="llamafile",
                modality="chat",
                command="gemma-3-1b-it-Q4_K_M.llamafile --ctx-size 8192",
                context_window=8192,
                model_path="gemma-3-1b-it-Q4_K_M.llamafile",
                prompt_format="chatml",
            ),
            ModelProfile(
                name="whisper-cli",
                provider="whisper",
                modality="stt",
                command="whisper audio.wav --model base --output_format txt",
                context_window=0,
                catalog_slug="whisper",
                runtime_fit="phone",
                integration_tier="managed",
            ),
            ModelProfile(
                name="piper-tts",
                provider="piper",
                modality="tts",
                command="piper --model en_US-lessac-medium.onnx --output_file speech.wav",
                context_window=0,
                model_path="en_US-lessac-medium.onnx",
                catalog_slug="piper",
                runtime_fit="phone",
                integration_tier="managed",
                install_asset_ids=["piper-en-us-lessac-medium-onnx", "piper-en-us-lessac-medium-config"],
            ),
            ModelProfile(
                name="qwen3-tts-voicedesign-brooklyn",
                provider="qwen3-tts",
                modality="tts",
                command="python -c \"from qwen_tts import Qwen3TTSModel; m=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign', device_map='auto', dtype='bfloat16'); m.generate_voice_design(text='<text>', language='English', instruct='<brooklyn-profile-instruction>')\"",
                context_window=0,
                enabled=False,
                catalog_slug="qwen3-tts",
                runtime_fit="server",
                integration_tier="expansion",
            ),
            ModelProfile(
                name="kokoro-82m-tts",
                provider="kokoro",
                modality="tts",
                command="python -c \"from kokoro import KPipeline; KPipeline(lang_code='a')('<text>', voice='af_heart')\"",
                context_window=0,
                enabled=False,
                catalog_slug="kokoro",
                runtime_fit="phone",
                integration_tier="expansion",
            ),
            ModelProfile(
                name="whisper.cpp-base-en",
                provider="whisper.cpp",
                modality="stt",
                command="whisper-cli -m ggml-base.en.bin -f audio.wav",
                context_window=0,
                model_path="ggml-base.en.bin",
                catalog_slug="whisper-cpp",
                runtime_fit="phone",
                integration_tier="managed",
                install_asset_ids=["whispercpp-ggml-base-en"],
            ),
            ModelProfile(
                name="whisper.cpp-base-en-vad",
                provider="whisper.cpp",
                modality="stt",
                command="whisper-cli --vad --vad-model ggml-silero-v6.2.0.bin -m ggml-base.en.bin -f audio.wav",
                context_window=0,
                model_path="ggml-base.en.bin",
                catalog_slug="whisper-cpp",
                runtime_fit="phone",
                integration_tier="managed",
                install_asset_ids=["whispercpp-ggml-base-en", "whispercpp-silero-vad-v6"],
            ),
            ModelProfile(
                name="sherpa-onnx-whisper-tiny-en",
                provider="sherpa-onnx",
                modality="stt",
                command="sherpa-onnx-offline --whisper-encoder tiny.en-encoder.int8.onnx --whisper-decoder tiny.en-decoder.int8.onnx --tokens tiny.en-tokens.txt audio.wav",
                context_window=0,
                model_path="sherpa-onnx-whisper-tiny.en/mordecai-sherpa-manifest.json",
                catalog_slug="sherpa-onnx",
                runtime_fit="phone",
                integration_tier="managed",
                install_asset_ids=["sherpa-onnx-whisper-tiny-en-archive", "sherpa-onnx-silero-vad"],
            ),
        ]