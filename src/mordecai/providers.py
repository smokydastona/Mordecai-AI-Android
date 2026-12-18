from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

from mordecai.models import ProviderHealthRecord

from mordecai.config import Settings
from mordecai_core.events import EventBus
from mordecai_core.provider_contracts import LlamaCppProvider, OllamaProvider, OpenAICompatibleProvider, ProviderCatalog, ProviderError, ProviderRequest, ProviderRequirements, RuleBasedProvider
from mordecai.proxy import SafeHttpClient
from mordecai.engineering.routing import ollama_profile, openai_compatible_profile, probe_provider
from mordecai.provider_pool import ProviderKeyPool


@dataclass
class ProviderReply:
    provider: str
    content: str


class ProviderRouter:
    def __init__(self, settings: Settings, proxy: SafeHttpClient, event_bus: EventBus | None = None) -> None:
        self.settings = settings
        self.proxy = proxy
        self.event_bus = event_bus
        provider_keys = dict(settings.provider_keys)
        if settings.openai_api_key:
            provider_keys.setdefault("openai-compatible", [])
            provider_keys["openai-compatible"] = list(dict.fromkeys([*provider_keys["openai-compatible"], settings.openai_api_key]))
        self.key_pool = ProviderKeyPool(provider_keys)
        self.fallback_order = list(settings.provider_fallback_order)
        self.catalog = ProviderCatalog(
            [
                RuleBasedProvider(),
                OpenAICompatibleProvider(settings, proxy, key_resolver=self.key_pool),
                OllamaProvider(settings),
                LlamaCppProvider(settings),
            ]
        )
        self._recent_decisions: list[dict[str, Any]] = []
        self._health_cache: list[ProviderHealthRecord] = []
        self._health_cache_at: datetime | None = None

    async def generate(self, system_prompt: str, message: str, context: str) -> ProviderReply:
        request = ProviderRequest(system_prompt=system_prompt, message=message, context=context)
        requirements = ProviderRequirements(
            requires_tool_calling=False,
            min_context_window=min(max(len(system_prompt) + len(message) + len(context), 0), 128000),
        )
        preferred_provider = self._preferred_provider_name()
        if self.settings.model_routing_preference == "user-selected":
            try:
                provider = self.catalog.get(preferred_provider)
            except KeyError as exc:
                detail = f"Selected chat provider '{preferred_provider}' has no implemented chat adapter."
                self._record_decision(preferred_provider, "unavailable", requirements, error=detail)
                raise ProviderError("provider-unavailable", detail) from exc
            if not self.catalog.supports(preferred_provider, requirements):
                detail = f"Selected chat provider '{preferred_provider}' does not satisfy the request capabilities."
                self._record_decision(preferred_provider, "unavailable", requirements, error=detail)
                raise ProviderError("provider-capability-unavailable", detail)
            self._record_decision(provider.name, "selected", requirements)
        else:
            try:
                provider = self.catalog.choose(requirements, preferred_name=preferred_provider)
            except KeyError:
                provider = self.catalog.get("rule-based")
                self._record_decision(provider.name, "fallback", requirements)
            else:
                self._record_decision(provider.name, "selected", requirements)
        try:
            result = await provider.chat(request)
        except asyncio.CancelledError:
            raise  # caller cancellation is not a provider failure
        except PermissionError:
            raise
        except Exception as exc:
            if provider.name == "rule-based":
                raise  # nothing left to fall back to; surface the failure
            if self.settings.model_routing_preference == "user-selected":
                classification = getattr(exc, "classification", type(exc).__name__)
                self._record_decision(provider.name, "failed", requirements,
                                      error=f"{classification}: {exc}")
                raise
            # A configured remote provider failed (network, HTTP, malformed
            # payload): degrade to the local rule-based provider and record
            # the classification instead of failing the user's chat turn.
            classification = getattr(exc, "classification", type(exc).__name__)
            self._record_decision(provider.name, "failed_fallback", requirements,
                                  error=f"{classification}: {exc}")
            fallback = self.catalog.get("rule-based")
            self._record_decision(fallback.name, "fallback", requirements)
            result = await fallback.chat(request)
        return ProviderReply(provider=result.provider, content=result.content)

    def attach_event_bus(self, event_bus: EventBus) -> None:
        self.event_bus = event_bus

    def capabilities(self) -> dict[str, dict[str, object]]:
        return self.catalog.capabilities_matrix()

    def provider_parity_snapshot(self) -> dict[str, Any]:
        return {
            "key_pools": self.key_pool.snapshot(),
            "fallback_order": list(self.fallback_order),
            "custom_header_providers": sorted(self.settings.provider_custom_headers.keys()),
            "proxy_provider_count": len(self.settings.provider_proxy_urls),
            "paid_provider_opt_in": self.settings.enable_coding_paid_models,
        }

    def recent_decisions(self) -> list[dict[str, Any]]:
        return list(self._recent_decisions[-20:])

    def preferred_provider_name(self) -> str:
        return self._preferred_provider_name()

    def health_snapshot(self, *, refresh: bool = False) -> list[ProviderHealthRecord]:
        now = datetime.now(UTC)
        if not refresh and self._health_cache_at is not None and now - self._health_cache_at < timedelta(minutes=5):
            return list(self._health_cache)

        preferred = self._preferred_provider_name()
        records = [
            ProviderHealthRecord(
                provider="rule-based",
                healthy=True,
                status="ready",
                details={
                    "local": True,
                    "preferred": preferred == "rule-based",
                    "reason": "Local fallback provider is always available.",
                },
                checked_at=now,
            )
        ]

        missing = []
        if not self.settings.openai_api_key:
            missing.append("openai_api_key")
        if not self.settings.openai_base_url:
            missing.append("openai_base_url")
        if not self.settings.openai_model:
            missing.append("openai_model")
        host = urlparse(self.settings.openai_base_url).hostname if self.settings.openai_base_url else None
        allowlisted = host in self.settings.allowed_domains if host else False
        healthy = not missing and allowlisted
        status = "ready" if healthy else "degraded"
        if healthy:
            openai_profile = openai_compatible_profile(base_url=self.settings.openai_base_url or "", model=self.settings.openai_model or "")
            openai_profile = openai_profile.__class__(**{**openai_profile.to_dict(), "custom_headers": dict(self.settings.provider_custom_headers.get("openai-compatible", {})), "proxy_url": self.settings.provider_proxy_urls.get("openai-compatible", "")})
            measured = probe_provider(openai_profile)
            healthy = measured.status == "healthy"
            status = "ready" if healthy else "degraded"
        else:
            measured = None
        records.append(
            ProviderHealthRecord(
                provider="openai-compatible",
                healthy=healthy,
                status=status,
                details={
                    "preferred": preferred == "openai-compatible",
                    "base_url": self.settings.openai_base_url,
                    "model": self.settings.openai_model,
                    "allowlisted_host": allowlisted,
                    "hostname": host,
                    "missing_config": missing,
                    "measured": measured is not None,
                    "probe_status": measured.status if measured else None,
                    "probe_latency_ms": measured.latency_ms if measured else None,
                    "probe_detail": measured.detail if measured else None,
                },
                checked_at=now,
            )
        )

        ollama_profile_value = ollama_profile(base_url=self.settings.ollama_base_url, model=self.settings.ollama_model or "")
        ollama_profile_value = ollama_profile_value.__class__(**{**ollama_profile_value.to_dict(), "custom_headers": dict(self.settings.provider_custom_headers.get("ollama", {})), "proxy_url": self.settings.provider_proxy_urls.get("ollama", "")})
        ollama = probe_provider(ollama_profile_value)
        records.append(ProviderHealthRecord(
            provider="ollama",
            healthy=ollama.status == "healthy",
            status="ready" if ollama.status == "healthy" else "degraded",
            details={
                "base_url": self.settings.ollama_base_url,
                "model": self.settings.ollama_model,
                "measured": True,
                "probe_status": ollama.status,
                "probe_latency_ms": ollama.latency_ms,
                "probe_detail": ollama.detail,
            },
            checked_at=now,
        ))

        for record in records:
            self.proxy.store.save_provider_health(record)
            if self.event_bus is not None:
                self.event_bus.publish(
                    "provider.health",
                    {"provider": record.provider, "healthy": record.healthy, "status": record.status},
                )
        self._health_cache = records
        self._health_cache_at = now
        return list(records)

    def _preferred_provider_name(self) -> str:
        if self.settings.model_routing_preference == "local-only":
            return "ollama"
        if self.settings.model_routing_preference == "free":
            if self.settings.openai_api_key:
                return "rule-based"
            return "rule-based"
        if self.settings.model_routing_preference == "user-selected" and self.settings.selected_model_profile:
            profiles = {
                "mordecai-cloud": "openai-compatible",
                "ollama-local": "ollama",
                "llama.cpp-qwen2.5-3b": "llama.cpp",
                "llamafile-gemma-3-1b": "llamafile",
            }
            selected = profiles.get(self.settings.selected_model_profile, self.settings.selected_model_profile)
            if selected == "openai-compatible":
                required_fields = [self.settings.openai_api_key, self.settings.openai_base_url, self.settings.openai_model]
                if all(required_fields):
                    return "openai-compatible"
                missing = []
                if not self.settings.openai_api_key:
                    missing.append("openai_api_key")
                if not self.settings.openai_base_url:
                    missing.append("openai_base_url")
                if not self.settings.openai_model:
                    missing.append("openai_model")
                import sys
                print(f"Warning: OpenAI config incomplete (missing: {', '.join(missing)}). Raising ProviderError for user-selected cloud profile.", file=sys.stderr)
                return "openai-compatible"
            return selected
        required_fields = [self.settings.openai_api_key, self.settings.openai_base_url, self.settings.openai_model]
        if all(required_fields):
            return "openai-compatible"
        if any(required_fields):
            missing = []
            if not self.settings.openai_api_key:
                missing.append("openai_api_key")
            if not self.settings.openai_base_url:
                missing.append("openai_base_url")
            if not self.settings.openai_model:
                missing.append("openai_model")
            import sys
            print(f"Warning: OpenAI config incomplete (missing: {', '.join(missing)}). Using rule-based provider instead.", file=sys.stderr)
        return "rule-based"

    def missing_openai_fields(self) -> list[str]:
        """Return list of required OpenAI config fields that are currently unset or empty.

        Callers can use this to display a user-friendly error or guide configuration.
        """
        missing: list[str] = []
        if not self.settings.openai_api_key:
            missing.append("openai_api_key")
        if not self.settings.openai_base_url:
            missing.append("openai_base_url")
        if not self.settings.openai_model:
            missing.append("openai_model")
        return missing

    def _record_decision(self, provider_name: str, outcome: str, requirements: ProviderRequirements,
                         *, error: str | None = None) -> None:
        decision = {
            "provider": provider_name,
            "outcome": outcome,
            "error": error,
            "requirements": {
                "requires_streaming": requirements.requires_streaming,
                "requires_vision": requirements.requires_vision,
                "requires_tool_calling": requirements.requires_tool_calling,
                "min_context_window": requirements.min_context_window,
                "prefer_local": requirements.prefer_local,
            },
        }
        self._recent_decisions.append(decision)
        self._recent_decisions = self._recent_decisions[-50:]
        if self.event_bus is not None:
            self.event_bus.publish(
                f"provider.{outcome}",
                {
                    "provider": provider_name,
                    "requirements": decision["requirements"],
                },
            )