from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Protocol

from mordecai.config import Settings
from mordecai.proxy import SafeHttpClient


@dataclass(frozen=True, slots=True)
class ProviderRequest:
    system_prompt: str
    message: str
    context: str


@dataclass(frozen=True, slots=True)
class ProviderResult:
    provider: str
    content: str


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    streaming: bool
    vision: bool
    tool_calling: bool
    max_context: int
    local: bool


@dataclass(frozen=True, slots=True)
class ProviderRequirements:
    requires_streaming: bool = False
    requires_vision: bool = False
    requires_tool_calling: bool = False
    min_context_window: int = 0
    prefer_local: bool = False


class ProviderError(RuntimeError):
    """Classified provider failure the router can fall back on."""

    def __init__(self, classification: str, detail: str = "") -> None:
        super().__init__(f"{classification}: {detail}")
        self.classification = classification
        self.detail = detail


class AIProvider(Protocol):
    name: str
    capabilities: ProviderCapabilities

    async def chat(self, request: ProviderRequest) -> ProviderResult:
        ...


class OpenAICompatibleProvider:
    name = "openai-compatible"
    # Honest capabilities: Mordecai's chat path sends no tools and does not
    # stream, so both are False until a real tool/streaming loop exists.
    # (An endpoint supporting a feature is not the same as Mordecai using it.)
    capabilities = ProviderCapabilities(
        streaming=False,
        vision=False,
        tool_calling=False,
        max_context=128000,
        local=False,
    )

    def __init__(self, settings: Settings, proxy: SafeHttpClient, key_resolver: object | None = None) -> None:
        self.settings = settings
        self.proxy = proxy
        self.key_resolver = key_resolver

    async def chat(self, request: ProviderRequest) -> ProviderResult:
        payload = {
            "model": self.settings.openai_model,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "system", "content": f"Context:\n{request.context}"},
                {"role": "user", "content": request.message},
            ],
        }
        api_key = self.settings.openai_api_key or ""
        if self.key_resolver is not None:
            resolved = self.key_resolver.next_key(self.name)
            if resolved:
                api_key = resolved
        headers = dict(self.settings.provider_custom_headers.get("openai-compatible", {}))
        headers["Authorization"] = f"Bearer {api_key}"
        try:
            response = await self.proxy.post_json(
                f"{self.settings.openai_base_url.rstrip('/')}/chat/completions",
                payload,
                headers=headers,
            )
        except Exception:
            if self.key_resolver is not None and api_key:
                self.key_resolver.mark_failed(self.name, api_key)
            raise
        try:
            content = response["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(
                "malformed-response",
                f"unexpected payload shape from {self.settings.openai_base_url!r}: {type(exc).__name__}") from exc
        if not isinstance(content, str) or not content:
            raise ProviderError("malformed-response", "response contained no message content")
        return ProviderResult(provider=self.name, content=content)


class RuleBasedProvider:
    name = "rule-based"
    capabilities = ProviderCapabilities(
        streaming=False,
        vision=False,
        tool_calling=False,
        max_context=4096,
        local=True,
    )

    async def chat(self, request: ProviderRequest) -> ProviderResult:
        lowered = request.message.lower()
        if "status" in lowered:
            content = "I remain stable, policy-bound, and ready. Ask for dashboard status for full telemetry."
        elif "backup" in lowered:
            content = "A backup snapshot can be created through the git backup endpoint when you are ready to commit current state."
        elif "improve" in lowered:
            content = "I can stage improvements as sandbox candidates, run tests, and present diffs before any live promotion."
        else:
            content = (
                "I am Mordecai. I operate with a formal, policy-driven runtime, a restricted network surface, "
                "sandboxed self-improvement, and a reversible git-backed workflow. "
                f"Relevant context: {request.context[:500]}"
            )
        return ProviderResult(provider=self.name, content=content)


class ProviderCatalog:
    def __init__(self, providers: list[AIProvider]) -> None:
        self._providers = {provider.name: provider for provider in providers}

    def names(self) -> list[str]:
        return sorted(self._providers)

    def get(self, name: str) -> AIProvider:
        return self._providers[name]

    def capabilities_matrix(self) -> dict[str, dict[str, object]]:
        return {name: asdict(provider.capabilities) for name, provider in sorted(self._providers.items())}

    def choose(self, requirements: ProviderRequirements, *, preferred_name: str | None = None) -> AIProvider:
        candidates = list(self._providers.values())
        if preferred_name and preferred_name in self._providers:
            preferred = self._providers[preferred_name]
            if self._supports(preferred.capabilities, requirements):
                return preferred
        ranked = sorted(candidates, key=lambda provider: self._rank(provider.capabilities, requirements), reverse=True)
        for provider in ranked:
            if self._supports(provider.capabilities, requirements):
                return provider
        raise KeyError("No provider satisfies the requested capability profile")

    def _supports(self, capabilities: ProviderCapabilities, requirements: ProviderRequirements) -> bool:
        if requirements.requires_streaming and not capabilities.streaming:
            return False
        if requirements.requires_vision and not capabilities.vision:
            return False
        if requirements.requires_tool_calling and not capabilities.tool_calling:
            return False
        if capabilities.max_context < requirements.min_context_window:
            return False
        if requirements.prefer_local and not capabilities.local:
            return False
        return True

    def _rank(self, capabilities: ProviderCapabilities, requirements: ProviderRequirements) -> tuple[int, int, int]:
        return (
            int(capabilities.local == requirements.prefer_local),
            int(capabilities.tool_calling),
            capabilities.max_context,
        )