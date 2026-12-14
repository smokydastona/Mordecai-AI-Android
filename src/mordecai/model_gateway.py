from __future__ import annotations

from dataclasses import dataclass

from mordecai.providers import ProviderReply, ProviderRouter


@dataclass(frozen=True, slots=True)
class ModelCapability:
    provider: str
    streaming: bool
    vision: bool
    tool_calling: bool
    max_context: int
    local: bool


class ModelGateway:
    """Expose the configured router without bypassing its policy and fallback."""

    def __init__(self, router: ProviderRouter) -> None:
        self.router = router

    async def generate(self, system_prompt: str, message: str, context: str) -> ProviderReply:
        return await self.router.generate(system_prompt, message, context)

    def capabilities(self) -> list[ModelCapability]:
        return [ModelCapability(provider=name, **values)
                for name, values in self.router.capabilities().items()]