"""Initial provider integration configuration helpers.

This module documents how each provider family can be configured through the
adapters implemented in Phase 3. Every entry here is a CONFIGURATION HINT only:

* Nothing is hardcoded as guaranteed free.
* Nothing is claimed to work until verified by the verification engine
  (Phase 5).
* Free-tier status is recorded as ``unverified`` for all community-sourced
  providers, regardless of what a directory claims.
* Providers are eligible for automatic routing only after verification sets
  ``auto_routable = True`` in the registry.

These helpers are pure functions: they build URLs and validate configuration,
they make no network calls and require no credentials.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse


@dataclass(frozen=True)
class ProviderIntegrationHint:
    provider_id: str
    display_name: str
    base_url_pattern: str
    auth_required: bool
    protocol: str  # openai | anthropic | custom | ollama | llama-cpp | native
    adapter: str  # openai-compatible | anthropic-compatible | custom | ollama | llama-cpp
    notes: list[str] = field(default_factory=list)
    free_tier_status: str = "unverified"  # unverified | documented-free | paid | retired
    eligible_for_auto_routing: bool = False  # never true until independently verified


# Providers that can be reached through the OpenAI-compatible adapter by
# supplying a custom base URL. These are integration hints, not endorsements.
OPEN_AI_COMPATIBLE_HINTS = (
    ProviderIntegrationHint(
        provider_id="groq",
        display_name="Groq",
        base_url_pattern="https://api.groq.com/openai/v1",
        auth_required=True,
        protocol="openai",
        adapter="openai-compatible",
        notes=[
            "OpenAI-compatible chat-completions endpoint.",
            "Free-tier rate limits and model list must be verified live; do not assume.",
        ],
    ),
    ProviderIntegrationHint(
        provider_id="openrouter",
        display_name="OpenRouter",
        base_url_pattern="https://openrouter.ai/api/v1",
        auth_required=True,
        protocol="openai",
        adapter="openai-compatible",
        notes=[
            "OpenAI-compatible endpoint that routes to many models.",
            "Free model availability is dynamic; verify each model before routing.",
        ],
    ),
    ProviderIntegrationHint(
        provider_id="cloudflare-workers-ai",
        display_name="Cloudflare Workers AI",
        base_url_pattern="https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
        auth_required=True,
        protocol="openai",
        adapter="openai-compatible",
        notes=[
            "Workers AI exposes an OpenAI-compatible chat-completions endpoint.",
            "Requires a Cloudflare account ID and API token; do not create paid resources.",
            "Free allocation and included models must be verified; not all models are free.",
        ],
    ),
    ProviderIntegrationHint(
        provider_id="cerebras",
        display_name="Cerebras",
        base_url_pattern="https://api.cerebras.ai/v1",
        auth_required=True,
        protocol="openai",
        adapter="openai-compatible",
        notes=["OpenAI-compatible endpoint; free eligibility must be verified."],
    ),
    ProviderIntegrationHint(
        provider_id="nvidia-nim",
        display_name="NVIDIA NIM",
        base_url_pattern="https://integrate.api.nvidia.com/v1",
        auth_required=True,
        protocol="openai",
        adapter="openai-compatible",
        notes=["NIM endpoints; determine which are accessible without paid billing."],
    ),
    ProviderIntegrationHint(
        provider_id="z-ai",
        display_name="Z.AI",
        base_url_pattern="https://api.z.ai/api/v1",
        auth_required=True,
        protocol="openai",
        adapter="openai-compatible",
        notes=["API compatibility and free eligibility must be verified."],
    ),
    ProviderIntegrationHint(
        provider_id="github-models",
        display_name="GitHub Models",
        base_url_pattern="https://models.github.ai/inference",
        auth_required=True,
        protocol="openai",
        adapter="openai-compatible",
        notes=[
            "GitHub Personal Access Token or fine-grained token (read:models) authenticates inference.",
            "Never request repository write permissions for inference.",
            "Model availability and GitHub usage limits must be verified live.",
            "Inference availability is distinct from GitHub repository access.",
        ],
    ),
    ProviderIntegrationHint(
        provider_id="sambanova",
        display_name="SambaNova",
        base_url_pattern="https://api.sambanova.ai/v1",
        auth_required=True,
        protocol="openai",
        adapter="openai-compatible",
        notes=["OpenAI-compatible endpoint; free eligibility must be verified."],
    ),
    ProviderIntegrationHint(
        provider_id="kilo",
        display_name="Kilo",
        base_url_pattern="https://ai-gateway.kilo.ai",
        auth_required=False,
        protocol="openai",
        adapter="openai-compatible",
        notes=["Anonymous gateway candidate; verify model availability and limits."],
    ),
    ProviderIntegrationHint(
        provider_id="pollinations",
        display_name="Pollinations",
        base_url_pattern="https://gen.pollinations.ai",
        auth_required=False,
        protocol="openai",
        adapter="openai-compatible",
        notes=["Anonymous candidate; verify model availability and limits."],
    ),
    ProviderIntegrationHint(
        provider_id="freeinference",
        display_name="FreeInference",
        base_url_pattern="https://api.freeinference.ai/v1",
        auth_required=False,
        protocol="openai",
        adapter="openai-compatible",
        notes=[
            "Community research inference endpoint; confirm the real URL from provider documentation.",
            "Authentication requirements and free status must be verified before routing.",
        ],
    ),
)

ANTHROPIC_COMPATIBLE_HINTS = (
    ProviderIntegrationHint(
        provider_id="anthropic-compatible-custom",
        display_name="Anthropic-compatible custom endpoint",
        base_url_pattern="https://{host}/v1",
        auth_required=True,
        protocol="anthropic",
        adapter="anthropic-compatible",
        notes=["For any provider exposing an Anthropic-compatible /v1/messages API."],
    ),
    ProviderIntegrationHint(
        provider_id="z-ai",
        display_name="Z.AI (Anthropic-compatible)",
        base_url_pattern="https://api.z.ai/api/v1",
        auth_required=True,
        protocol="anthropic",
        adapter="anthropic-compatible",
        notes=["Anthropic-compatible messages endpoint alternative to the OpenAI-compatible configuration."],
    ),
    ProviderIntegrationHint(
        provider_id="openrouter",
        display_name="OpenRouter (Anthropic-compatible)",
        base_url_pattern="https://openrouter.ai/api/v1",
        auth_required=True,
        protocol="anthropic",
        adapter="anthropic-compatible",
        notes=["Separate endpoint configuration from OpenRouter's OpenAI-compatible API."],
    ),
)

LOCAL_INFERENCE_HINTS = (
    ProviderIntegrationHint(
        provider_id="ollama",
        display_name="Ollama",
        base_url_pattern="http://{host}:{port}",
        auth_required=False,
        protocol="ollama",
        adapter="ollama",
        notes=[
            "Local inference server. Requires user-authorized endpoint configuration.",
            "Do not expose to the internet automatically.",
        ],
    ),
    ProviderIntegrationHint(
        provider_id="lm-studio",
        display_name="LM Studio",
        base_url_pattern="http://{host}:{port}",
        auth_required=False,
        protocol="openai",
        adapter="openai-compatible",
        notes=[
            "LM Studio exposes a local OpenAI-compatible API.",
            "Configure the server endpoint and select installed models.",
        ],
    ),
    ProviderIntegrationHint(
        provider_id="llama.cpp",
        display_name="llama.cpp server",
        base_url_pattern="http://{host}:{port}",
        auth_required=False,
        protocol="llama-cpp",
        adapter="llama-cpp",
        notes=["Compatible llama.cpp server endpoint."],
    ),
)

# Google AI Studio exposes the native Gemini API, which is not OpenAI- or
# Anthropic-compatible. It is configured through a dedicated Gemini adapter.
# The free tier is account-gated and rate-limited; paid Google Cloud services
# are never used as a hidden fallback and billing is never activated automatically.
GOOGLE_AI_STUDIO_HINTS = (
    ProviderIntegrationHint(
        provider_id="google-ai-studio",
        display_name="Google AI Studio (Gemini)",
        base_url_pattern="https://generativelanguage.googleapis.com/v1beta",
        auth_required=True,
        protocol="custom",
        adapter="gemini",
        notes=[
            "Authenticate with a Google AI Studio API key (not a Google Cloud billing account).",
            "Do not silently enable Google Cloud billing or paid endpoints.",
            "Not every Gemini model is free; model eligibility is checked per-model.",
            "Free tier has regional restrictions and rate limits.",
        ],
        free_tier_status="documented-free",
        eligible_for_auto_routing=False,
    ),
)

# Providers that require payment cards, billing activation, subscriptions, or
# paid credits must be classified separately and disabled by default.
PAID_OR_CARD_HINTS = (
    ProviderIntegrationHint(
        provider_id="mistral-codestral",
        display_name="Mistral / Codestral",
        base_url_pattern="https://api.mistral.ai/v1",
        auth_required=True,
        protocol="custom",
        adapter="custom",
        notes=["Mistral API eligibility must be verified; not assumed free."],
    ),
    ProviderIntegrationHint(
        provider_id="cohere",
        display_name="Cohere",
        base_url_pattern="https://api.cohere.ai/v1",
        auth_required=True,
        protocol="custom",
        adapter="custom",
        notes=["Cohere API eligibility must be verified; not assumed free."],
    ),
)


def cloudflare_workers_ai_base_url(account_id: str) -> str:
    """Build the Workers AI OpenAI-compatible base URL for an account.

    The caller must still configure the model, token, and verify free-tier
    eligibility. This does not contact Cloudflare or create any resource.
    """
    if not account_id or not account_id.strip():
        raise ValueError("Cloudflare account ID is required")
    return f"https://api.cloudflare.com/client/v4/accounts/{account_id.strip()}/ai/v1"


def ollama_base_url(host: str = "127.0.0.1", port: int = 11434) -> str:
    return f"http://{host}:{port}"


def lm_studio_base_url(host: str = "127.0.0.1", port: int = 1234) -> str:
    return f"http://{host}:{port}"


def llama_cpp_base_url(host: str = "127.0.0.1", port: int = 8080) -> str:
    return f"http://{host}:{port}"


# Schemes that are never acceptable for a provider base URL.
_UNSAFE_SCHEMES = re.compile(r"^(file|ftp|jar|data|javascript|vbscript|ws|wss):", re.IGNORECASE)


def validate_provider_base_url(url: str, *, allow_private: bool = False) -> str:
    """Validate a provider base URL.

    Returns the normalized URL. Raises ValueError for unsafe schemes, malformed
    URLs, or (unless ``allow_private``) private/reserved-network addresses.

    Local inference endpoints (Ollama, LM Studio, llama.cpp) require the caller
    to pass ``allow_private=True`` after explicit user authorization.
    """
    if not url or not isinstance(url, str):
        raise ValueError("provider base URL is required")
    url = url.strip()
    if _UNSAFE_SCHEMES.match(url):
        raise ValueError(f"unsafe URL scheme: {url!r}")
    try:
        parsed = urlparse(url)
    except Exception as exc:
        raise ValueError(f"malformed provider URL: {url!r}") from exc
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"unsupported URL scheme: {parsed.scheme!r}")
    if not parsed.hostname:
        raise ValueError(f"provider URL has no host: {url!r}")
    if not allow_private:
        try:
            host = ipaddress.ip_address(parsed.hostname)
        except ValueError:
            host = None  # a hostname, not a literal IP; allow it
        if host is not None and (
            host.is_private or host.is_loopback or host.is_reserved
        ):
            raise ValueError(
                f"private/loopback address not allowed without explicit authorization: {url!r}"
            )
    return url.rstrip("/")


def list_integration_hints() -> list[ProviderIntegrationHint]:
    hints = list(OPEN_AI_COMPATIBLE_HINTS) + list(ANTHROPIC_COMPATIBLE_HINTS)
    hints += list(LOCAL_INFERENCE_HINTS) + list(GOOGLE_AI_STUDIO_HINTS) + list(PAID_OR_CARD_HINTS)
    return hints
