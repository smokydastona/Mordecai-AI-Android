"""Seed data for the provider registry sourced from free-AI discovery directories.

This module registers the well-known free AI providers documented in the community
discovery sources (Phase 4) as :class:`~mordecai_core.provider_registry.ProviderRecord`
entries. It is intentionally conservative:

* Every seeded provider enters the registry with
  ``verification_status = "unverified"`` and ``auto_routable = False``.
  It is **not** eligible for automatic routing until the verification engine
  (Phase 5) confirms it works live.
* No model capabilities, context windows, or rate limits are invented. Models are
  left empty here; discovery/verification populate them from live `/models`
  responses and test requests.
* Free-tier *category* reflects what the discovery sources document (e.g.
  account-required free tier, anonymous access, or local inference). It is a
  classification statement, not a guarantee the provider works or remains free.

The four discovery sources are:

1. https://github.com/RitOnchain/awesome-free-ai-apis
2. https://github.com/OuterSpacee/free-ai-apis
3. https://github.com/cheahjs/free-llm-api-resources
4. https://github.com/mnfst/awesome-free-llm-apis
"""

from __future__ import annotations

from typing import Any

from mordecai_core.provider_discovery import DiscoverySource, ProvenanceFact
from mordecai_core.provider_registry import (
    HealthStatus,
    ModelRateLimit,
    ProviderCategory,
    ProviderQuota,
    ProviderRecord,
    VerificationStatus,
    ApiProtocol,
)

_DISCOVERY_SOURCES: list[DiscoverySource] = [
    DiscoverySource(
        source_id="ritonchain-awesome-free-ai-apis",
        name="awesome-free-ai-apis",
        url="https://raw.githubusercontent.com/RitOnchain/awesome-free-ai-apis/main/README.md",
        kind="github-readme",
    ),
    DiscoverySource(
        source_id="outerspacee-free-ai-apis",
        name="free-ai-apis",
        url="https://raw.githubusercontent.com/OuterSpacee/free-ai-apis/main/README.md",
        kind="github-readme",
    ),
    DiscoverySource(
        source_id="cheahjs-free-llm-api-resources",
        name="free-llm-api-resources",
        url="https://raw.githubusercontent.com/cheahjs/free-llm-api-resources/main/README.md",
        kind="github-readme",
    ),
    DiscoverySource(
        source_id="mnfst-awesome-free-llm-apis",
        name="awesome-free-llm-apis",
        url="https://raw.githubusercontent.com/mnfst/awesome-free-llm-apis/main/README.md",
        kind="github-readme",
    ),
]


def default_discovery_sources() -> list[DiscoverySource]:
    """Return the default community discovery sources configured for Mordecai.

    These are discovery sources, not authoritative guarantees. Every provider
    discovered from them enters the registry unverified and non-routable.
    """
    return list(_DISCOVERY_SOURCES)


def _discovery_provenance(source_id: str, field: str, fact: str) -> list[str]:
    """Stable provenance strings referencing the discovery source that documented a fact."""
    source = next((s for s in _DISCOVERY_SOURCES if s.source_id == source_id), None)
    url = source.url if source else "https://github.com"
    return [f"{source_id}|{field}|{fact}|{url}"]


# ---------------------------------------------------------------------------
# Seeded providers
# ---------------------------------------------------------------------------
#
# Each tuple: (provider_id, name, category, base_url, protocol, auth_required,
#              free_tier_source_id, notes)
#
# Categories reflect documented access models, not live-verified free status.
# Providers requiring no API key are "anonymous-free"; providers requiring an
# account but no billing are "free-with-account"; local runners are
# "local-inference". All are unverified until tested live.

_SEED_PROVIDERS: tuple[dict[str, Any], ...] = (
    {
        "provider_id": "groq",
        "name": "Groq",
        "category": ProviderCategory.FREE_WITH_ACCOUNT,
        "api_base_url": "https://api.groq.com/openai/v1",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": ["api_key"],
        "account_required": True,
        "card_required": False,
        "free_tier_source_id": "ritonchain-awesome-free-ai-apis",
        "known_limitations": [
            "Free-tier rate limits and model list must be verified live; do not assume.",
            "Documented as account-based free tier; eligibility not live-verified.",
        ],
    },
    {
        "provider_id": "openrouter",
        "name": "OpenRouter",
        "category": ProviderCategory.FREE_WITH_ACCOUNT,
        "api_base_url": "https://openrouter.ai/api/v1",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": ["api_key"],
        "account_required": True,
        "card_required": False,
        "free_tier_source_id": "mnfst-awesome-free-llm-apis",
        "known_limitations": [
            "Free model availability is dynamic; verify each model before routing.",
            "Provider-specific failures possible; not guaranteed free for all models.",
        ],
    },
    {
        "provider_id": "cerebras",
        "name": "Cerebras",
        "category": ProviderCategory.FREE_WITH_ACCOUNT,
        "api_base_url": "https://api.cerebras.ai/v1",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": ["api_key"],
        "account_required": True,
        "card_required": False,
        "free_tier_source_id": "cheahjs-free-llm-api-resources",
        "known_limitations": [
            "OpenAI-compatible endpoint; free access must be verified live.",
        ],
    },
    {
        "provider_id": "nvidia-nim",
        "name": "NVIDIA NIM",
        "category": ProviderCategory.FREE_WITH_ACCOUNT,
        "api_base_url": "https://integrate.api.nvidia.com/v1",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": ["api_key"],
        "account_required": True,
        "card_required": False,
        "free_tier_source_id": "outerspacee-free-ai-apis",
        "known_limitations": [
            "Only endpoints/models accessible without paid billing are eligible.",
            "Do not enable services requiring a paid subscription or account activation.",
        ],
    },
    {
        "provider_id": "z-ai",
        "name": "Z.AI",
        "category": ProviderCategory.FREE_WITH_ACCOUNT,
        "api_base_url": "https://api.z.ai/api/v1",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": ["api_key"],
        "account_required": True,
        "card_required": False,
        "free_tier_source_id": "cheahjs-free-llm-api-resources",
        "known_limitations": [
            "API compatibility, free eligibility, model availability, and limits must be verified live.",
        ],
    },
    {
        "provider_id": "sambanova",
        "name": "SambaNova",
        "category": ProviderCategory.FREE_WITH_ACCOUNT,
        "api_base_url": "https://api.sambanova.ai/v1",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": ["api_key"],
        "account_required": True,
        "card_required": False,
        "free_tier_source_id": "outerspacee-free-ai-apis",
        "known_limitations": [
            "Free access and API compatibility must be verified live.",
        ],
    },
    {
        "provider_id": "kilo",
        "name": "Kilo",
        "category": ProviderCategory.ANONYMOUS_FREE,
        "api_base_url": "https://api.kilo.chat/v1",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": [],
        "account_required": False,
        "card_required": False,
        "free_tier_source_id": "mnfst-awesome-free-llm-apis",
        "known_limitations": [
            "Works without an account or API key; free status not live-verified.",
        ],
    },
    {
        "provider_id": "pollinations",
        "name": "Pollinations",
        "category": ProviderCategory.ANONYMOUS_FREE,
        "api_base_url": "https://text.pollinations.ai/v1",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": [],
        "account_required": False,
        "card_required": False,
        "free_tier_source_id": "mnfst-awesome-free-llm-apis",
        "known_limitations": [
            "Anonymous free access; availability and model list not live-verified.",
        ],
    },
    {
        "provider_id": "cohere",
        "name": "Cohere",
        "category": ProviderCategory.FREE_WITH_ACCOUNT,
        "api_base_url": "https://api.cohere.ai/v1",
        "api_protocol": ApiProtocol.CUSTOM,
        "auth_requirements": ["api_key"],
        "account_required": True,
        "card_required": False,
        "free_tier_source_id": "ritonchain-awesome-free-ai-apis",
        "known_limitations": [
            "Cohere API eligibility must be verified; not assumed free.",
            "Protocol is Cohere-native, not OpenAI/Anthropic-compatible by default.",
        ],
    },
    {
        "provider_id": "ollama",
        "name": "Ollama (local)",
        "category": ProviderCategory.LOCAL_INFERENCE,
        "api_base_url": "http://127.0.0.1:11434",
        "api_protocol": ApiProtocol.OLLAMA,
        "auth_requirements": [],
        "account_required": False,
        "card_required": False,
        "free_tier_source_id": "cheahjs-free-llm-api-resources",
        "known_limitations": [
            "Runs on user hardware; private endpoint requires explicit user authorization.",
            "Model availability and hardware suitability not yet verified.",
        ],
    },
    {
        "provider_id": "lm-studio",
        "name": "LM Studio (local)",
        "category": ProviderCategory.LOCAL_INFERENCE,
        "api_base_url": "http://127.0.0.1:1234",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": [],
        "account_required": False,
        "card_required": False,
        "free_tier_source_id": "mnfst-awesome-free-llm-apis",
        "known_limitations": [
            "OpenAI-compatible local server; endpoint requires explicit user authorization.",
            "Not verified until a live health check succeeds.",
        ],
    },
    {
        "provider_id": "llama.cpp",
        "name": "llama.cpp server (local)",
        "category": ProviderCategory.LOCAL_INFERENCE,
        "api_base_url": "http://127.0.0.1:8080",
        "api_protocol": ApiProtocol.LLAMA_CPP,
        "auth_requirements": [],
        "account_required": False,
        "card_required": False,
        "free_tier_source_id": "cheahjs-free-llm-api-resources",
        "known_limitations": [
            "Compatible llama.cpp server endpoint; private endpoint requires explicit user authorization.",
            "Not verified until a live health check succeeds.",
        ],
    },
    {
        "provider_id": "cloudflare-workers-ai",
        "name": "Cloudflare Workers AI",
        "category": ProviderCategory.FREE_WITH_ACCOUNT,
        "api_base_url": "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/",
        "api_protocol": ApiProtocol.OPENAI,
        "auth_requirements": ["api_token", "account_id"],
        "account_required": True,
        "card_required": False,
        "free_tier_source_id": "ritonchain-awesome-free-ai-apis",
        "known_limitations": [
            "Requires a Cloudflare account ID and API token; do not create paid resources.",
            "Free allocation and included models must be verified; not all models are free.",
            "Usable as an optional provider, not a mandatory dependency.",
        ],
    },
)


def seed_default_providers(registry: Any) -> list[str]:
    """Register the default free-tier provider entries into ``registry``.

    Seeded providers are enabled but unverified and non-routable. They become
    eligible for automatic routing only after the verification engine sets
    ``verification_status = "verified"`` and ``auto_routable = True``.

    Returns the list of provider IDs registered.
    """
    from mordecai_core.provider_registry import ProviderRegistry  # deferred import

    if not isinstance(registry, ProviderRegistry):
        raise TypeError("registry must be a ProviderRegistry instance")

    registered: list[str] = []
    for entry in _SEED_PROVIDERS:
        provider_id = str(entry["provider_id"])
        source_id = str(entry["free_tier_source_id"])
        provenance = _discovery_provenance(
            source_id,
            "provider_entry",
            f"Registered from community discovery source {source_id}",
        )
        record = ProviderRecord(
            provider_id=provider_id,
            name=str(entry["name"]),
            category=entry["category"].value,
            api_base_url=str(entry["api_base_url"]),
            api_protocol=entry["api_protocol"].value,
            auth_requirements=list(entry["auth_requirements"]),
            models={},
            streaming_support=False,
            tool_calling_support=False,
            vision_support=False,
            embedding_support=False,
            structured_output_support=False,
            free_tier_classification=entry["category"].value,
            rate_limits=ModelRateLimit(
                notes="Rate limits not yet live-verified; values not invented."
            ),
            quota=None,
            geographic_restrictions=[],
            account_required=bool(entry["account_required"]),
            card_required=bool(entry["card_required"]),
            terms_of_service_url=None,
            privacy_policy_url=None,
            last_verification_timestamp=None,
            verification_status=VerificationStatus.UNVERIFIED.value,
            health_status=HealthStatus.UNKNOWN.value,
            known_limitations=list(entry["known_limitations"]),
            enabled=True,
            auto_routable=False,
            provenance=provenance,
            discovered_at=None,
        )
        registry.register_provider(record)
        registered.append(provider_id)
    return registered


__all__ = [
    "default_discovery_sources",
    "seed_default_providers",
]
