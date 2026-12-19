from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from mordecai.config import ensure_state_dirs, get_settings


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
        return [ModelProfile(**item) for item in payload]

    def save(self, profiles: list[ModelProfile]) -> None:
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(profile) for profile in profiles]
        self.registry_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def get(self, name: str) -> ModelProfile:
        for profile in self.load():
            if profile.name == name:
                return profile
        raise KeyError(f"Unknown model profile '{name}'")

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

    @staticmethod
    def default_profiles() -> list[ModelProfile]:
        return [
            ModelProfile(
                name="mordecai-cloud",
                provider="openai-compatible",
                modality="chat",
                command="python -m mordecai_core.agent --interactive",
                context_window=8192,
                prompt_format="chat-completions",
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
                # Upstream API (qwen-tts): Qwen3TTSModel.generate_voice_design(
                # text=..., language='English', instruct=<profile instruction>).
                # Profiles live in mordecai.engineering.voices; 1.7B BF16 is
                # server-class, so this profile stays disabled until an
                # operator-approved server/quantized install exists.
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
                # Upstream API (kokoro): KPipeline(lang_code='a')(text, voice=<af_*/am_*>).
                # Phone-class candidate; stays disabled until benchmarked/managed.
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