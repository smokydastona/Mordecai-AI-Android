from __future__ import annotations

from typing import TYPE_CHECKING

from mordecai.avatar import classify_avatar_emotion
from mordecai.models import ChatResponse

if TYPE_CHECKING:
    from mordecai.agent import MordecaiRuntime


class AgentOrchestrator:
    """Coordinate one chat turn using the runtime's established services."""

    def __init__(self, runtime: MordecaiRuntime) -> None:
        self.runtime = runtime

    async def chat(self, message: str) -> ChatResponse:
        runtime = self.runtime
        runtime.sessions.append("user", message)
        runtime._remember_from_message(message)
        actions: list[str] = []
        lowered = message.lower().strip()
        context = runtime._build_context(message)

        if lowered.startswith("override:"):
            reply = "Override acknowledged. Safety and physical-harm constraints remain in force."
            provider_name = "policy-engine"
            actions.append("override-acknowledged")
        elif lowered.startswith("github search "):
            query = message[len("github search ") :].strip()
            results = await runtime.proxy.github_search_repositories(query, 5)
            reply = "\n".join(f"- {item['full_name']} ({item['stars']} stars): {item['url']}" for item in results) or "No repositories found."
            provider_name = "github-search"
            actions.append("github-search")
        elif lowered.startswith("fetch "):
            url = message[len("fetch ") :].strip()
            text = await runtime.proxy.fetch_text(url)
            reply = text[:2000]
            provider_name = "safe-proxy"
            actions.append("fetch-url")
        else:
            provider_reply = await runtime.model_gateway.generate(runtime.system_prompt, message, context)
            reply = provider_reply.content
            provider_name = provider_reply.provider

        runtime.sessions.append("assistant", reply)
        runtime.avatar_emotion = classify_avatar_emotion(reply, actions)
        return ChatResponse(reply=reply, provider=provider_name, actions=actions,
                            memory_count=len(runtime.sessions.history()))