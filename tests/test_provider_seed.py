"""Tests for mordecai_core.provider_seed.

All tests are deterministic and offline: they never contact a discovery source
or a live provider. Seeded providers must remain unverified and non-routable.
"""

from __future__ import annotations

from typing import Any

import pytest

from mordecai_core.provider_registry import (
    ProviderCategory,
    ProviderRegistry,
    VerificationStatus,
)
from mordecai_core.provider_seed import default_discovery_sources, seed_default_providers


def _make_registry() -> ProviderRegistry:
    import tempfile

    return ProviderRegistry(tempfile.mkdtemp())


def test_default_discovery_sources_returns_the_four_sources():
    sources = default_discovery_sources()
    source_ids = {s.source_id for s in sources}
    assert len(sources) == 4
    assert source_ids == {
        "ritonchain-awesome-free-ai-apis",
        "outerspacee-free-ai-apis",
        "cheahjs-free-llm-api-resources",
        "mnfst-awesome-free-llm-apis",
    }
    for source in sources:
            assert source.enabled is True
            assert source.kind == "github-readme"
            assert source.url.startswith("https://raw.githubusercontent.com/")


def test_seed_registers_all_free_tier_providers():
    registry = _make_registry()
    registered = seed_default_providers(registry)
    assert len(registered) == 13
    for provider_id in registered:
        record = registry.get_provider(provider_id)
        assert record is not None, provider_id
        assert record.enabled is True
        # Free-eligible categories only: never paid/card-required/trial.
        assert record.is_free_eligible()
        assert record.category not in ("card-required", "trial-promotional", "paid")


def test_seed_providers_are_unverified_and_non_routable():
    registry = _make_registry()
    seed_default_providers(registry)
    for provider in registry.list_providers():
        assert provider.verification_status == VerificationStatus.UNVERIFIED, provider.provider_id
        assert provider.auto_routable is False, provider.provider_id
        assert provider.can_auto_route() is False
        assert provider.health_status == "unknown"


def test_seed_providers_have_discovery_provenance():
    registry = _make_registry()
    seed_default_providers(registry)
    source_urls = {s.url for s in default_discovery_sources()}
    for provider in registry.list_providers():
        assert provider.provenance, provider.provider_id
        # Every provenance string must reference one of the discovery source URLs.
        assert any(url in p for p in provider.provenance for url in source_urls), provider.provider_id


def test_seed_local_inference_providers_use_private_endpoints():
    registry = _make_registry()
    seed_default_providers(registry)
    for provider_id in ("ollama", "lm-studio", "llama.cpp"):
        record = registry.get_provider(provider_id)
        assert record is not None
        assert record.category == ProviderCategory.LOCAL_INFERENCE.value, record.category
        assert record.account_required is False
        assert record.api_base_url is not None
        assert record.api_base_url.startswith("http://127.0.0.1:")


def test_seed_entry_count_stable():
    registry = _make_registry()
    seed_default_providers(registry)
    assert len(registry.list_providers()) == 13


def test_registering_seed_twice_replaces_records():
    registry = _make_registry()
    seed_default_providers(registry)
    first = registry.get_provider("groq")
    seed_default_providers(registry)
    second = registry.get_provider("groq")
    assert second is not None
    assert second.provider_id == first.provider_id

