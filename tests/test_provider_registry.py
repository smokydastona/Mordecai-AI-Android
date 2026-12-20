"""Tests for the mordecai provider registry (mordecai_core.provider_registry).

These tests are deterministic and require no external provider or network.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mordecai_core.provider_registry import (
    ApiProtocol,
    HealthStatus,
    ModelRateLimit,
    ModelRecord,
    ProviderCategory,
    ProviderQuota,
    ProviderRecord,
    ProviderRegistry,
    VerificationStatus,
)


def _provider(
    provider_id: str = "test-provider",
    *,
    category: str = ProviderCategory.PERMANENT_FREE,
    enabled: bool = True,
    auto_routable: bool = False,
    verification_status: str = VerificationStatus.UNVERIFIED,
    card_required: bool = False,
    models: dict[str, ModelRecord] | None = None,
    streaming_support: bool = False,
    tool_calling_support: bool = False,
    vision_support: bool = False,
    embedding_support: bool = False,
    structured_output_support: bool = False,
) -> ProviderRecord:
    return ProviderRecord(
        provider_id=provider_id,
        name=f"Provider {provider_id}",
        category=category,
        api_protocol=ApiProtocol.OPENAI,
        auth_requirements=["api-key"],
        models=models or {},
        streaming_support=streaming_support,
        tool_calling_support=tool_calling_support,
        vision_support=vision_support,
        embedding_support=embedding_support,
        structured_output_support=structured_output_support,
        free_tier_classification=category,
        card_required=card_required,
        verification_status=verification_status,
        enabled=enabled,
        auto_routable=auto_routable,
    )


def test_register_and_get_provider(tmp_path):
    registry = ProviderRegistry(tmp_path)
    provider = _provider("alpha", streaming_support=True)
    registry.register_provider(provider)

    fetched = registry.get_provider("alpha")
    assert fetched is not None
    assert fetched.provider_id == "alpha"
    assert fetched.name == "Provider alpha"
    assert fetched.api_protocol == ApiProtocol.OPENAI
    assert fetched.streaming_support is True

    assert registry.get_provider("does-not-exist") is None


def test_register_persists_across_instances(tmp_path):
    provider = _provider("beta")
    ProviderRegistry(tmp_path).register_provider(provider)

    second = ProviderRegistry(tmp_path)
    fetched = second.get_provider("beta")
    assert fetched is not None
    assert fetched.provider_id == "beta"
    assert fetched.updated_at  # persisted as a non-empty timestamp
    # The save path regenerates updated_at, so only the stable identity matters.


def test_list_providers_sorted_and_enabled_filter(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("zebra", category=ProviderCategory.PAID))
    registry.register_provider(_provider("alpha", enabled=False))
    registry.register_provider(_provider("mike"))

    all_ids = [p.provider_id for p in registry.list_providers()]
    assert all_ids == ["alpha", "mike", "zebra"]
    assert [p.provider_id for p in registry.list_providers(enabled_only=True)] == [
        "mike",
        "zebra",
    ]


def test_enable_and_disable_provider(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("toggle"))
    assert registry.get_provider("toggle").enabled is True

    assert registry.disable_provider("toggle") is True
    assert registry.get_provider("toggle").enabled is False
    assert registry.get_provider("toggle").auto_routable is False

    assert registry.enable_provider("toggle") is True
    assert registry.get_provider("toggle").enabled is True
    # Re-enabling does not re-grant auto-routable; that requires verification.
    assert registry.get_provider("toggle").auto_routable is False

    assert registry.disable_provider("missing") is False


def test_disable_category(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("paid-one", category=ProviderCategory.PAID))
    registry.register_provider(_provider("paid-two", category=ProviderCategory.PAID))
    registry.register_provider(_provider("free-one", category=ProviderCategory.PERMANENT_FREE))

    changed = registry.disable_category(ProviderCategory.PAID)
    assert changed == 2
    assert registry.get_provider("paid-one").enabled is False
    assert registry.get_provider("paid-two").auto_routable is False
    assert registry.get_provider("free-one").enabled is True


def test_free_eligible_categories_exclude_paid_card_trial(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("pf", category=ProviderCategory.PERMANENT_FREE))
    registry.register_provider(_provider("fra", category=ProviderCategory.FREE_RENEWABLE_QUOTA))
    registry.register_provider(_provider("anon", category=ProviderCategory.ANONYMOUS_FREE))
    registry.register_provider(_provider("acct", category=ProviderCategory.FREE_WITH_ACCOUNT))
    registry.register_provider(_provider("card", category=ProviderCategory.CARD_REQUIRED, card_required=True))
    registry.register_provider(_provider("trial", category=ProviderCategory.TRIAL_PROMOTIONAL))
    registry.register_provider(_provider("paid", category=ProviderCategory.PAID))

    free = {p.provider_id for p in registry.free_eligible_providers()}
    assert free == {"pf", "fra", "anon", "acct"}

    non_free = {p.provider_id for p in registry.non_free_providers()}
    assert non_free == {"card", "trial", "paid"}


def test_can_auto_route_requires_verification_and_free_category(tmp_path):
    registry = ProviderRegistry(tmp_path)

    # Verified free provider with auto_routable -> routable.
    verified = _provider("verified", verification_status=VerificationStatus.VERIFIED, auto_routable=True)
    registry.register_provider(verified)
    assert registry.get_provider("verified").can_auto_route() is True

    # Auto-routable but unverified -> not routable.
    unverified = _provider("unverified", auto_routable=True)
    registry.register_provider(unverified)
    assert registry.get_provider("unverified").can_auto_route() is False

    # Verified but disabled -> not routable.
    disabled = _provider(
        "disabled", verification_status=VerificationStatus.VERIFIED,
        auto_routable=True, enabled=False,
    )
    registry.register_provider(disabled)
    assert registry.get_provider("disabled").can_auto_route() is False

    # Card-required, verified, auto_routable -> not routable (category blocks).
    card = _provider(
        "card", category=ProviderCategory.CARD_REQUIRED, card_required=True,
        verification_status=VerificationStatus.VERIFIED, auto_routable=True,
    )
    registry.register_provider(card)
    assert registry.get_provider("card").can_auto_route() is False

    # Trial/promotional, verified, auto_routable -> not routable.
    trial = _provider(
        "trial", category=ProviderCategory.TRIAL_PROMOTIONAL,
        verification_status=VerificationStatus.VERIFIED, auto_routable=True,
    )
    registry.register_provider(trial)
    assert registry.get_provider("trial").can_auto_route() is False

    # Paid, verified, auto_routable -> not routable.
    paid = _provider(
        "paid", category=ProviderCategory.PAID,
        verification_status=VerificationStatus.VERIFIED, auto_routable=True,
    )
    registry.register_provider(paid)
    assert registry.get_provider("paid").can_auto_route() is False

    auto_routable = registry.auto_routable_providers()
    assert [p.provider_id for p in auto_routable] == ["verified"]


def test_set_auto_routable(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("flip"))
    assert registry.set_auto_routable("flip", True) is True
    assert registry.get_provider("flip").auto_routable is True
    assert registry.set_auto_routable("flip", True) is True  # idempotent
    assert registry.set_auto_routable("missing", True) is False


def test_set_verification_status_revokes_auto_routable_on_failure(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(
        _provider("prov", verification_status=VerificationStatus.VERIFIED, auto_routable=True)
    )
    registry.set_verification_status("prov", VerificationStatus.FAILED)
    record = registry.get_provider("prov")
    assert record.verification_status == VerificationStatus.FAILED.value
    assert record.auto_routable is False
    assert record.last_verification_timestamp is not None


def test_set_health(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("health"))
    assert registry.set_health("health", HealthStatus.DEGRADED) is True
    assert registry.get_provider("health").health_status == HealthStatus.DEGRADED.value
    assert registry.set_health("missing", HealthStatus.HEALTHY) is False


def test_model_lookup(tmp_path):
    models = {
        "small": ModelRecord(
            model_id="small", name="Small", context_window=4096,
            capabilities=["chat"], free_tier_eligible=True, verified=True,
        ),
        "large": ModelRecord(
            model_id="large", name="Large", context_window=131072,
            capabilities=["chat", "streaming", "tool_calling"],
            free_tier_eligible=True, verified=True,
        ),
    }
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("models", models=models))

    assert registry.get_model("models", "small").context_window == 4096
    assert registry.get_model("models", "missing") is None
    assert registry.get_model("missing", "small") is None

    listed = [m.model_id for m in registry.list_models("models")]
    assert listed == ["large", "small"]


def test_supports_capability_detection(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(
        _provider("caps", streaming_support=True, tool_calling_support=False,
                  vision_support=True, embedding_support=False)
    )
    record = registry.get_provider("caps")
    assert record.supports("streaming") is True
    assert record.supports("tool_calling") is False
    assert record.supports("vision") is True
    assert record.supports("embedding") is False
    assert record.supports("nonexistent") is False


def test_schema_version_and_migration(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("mig"))
    assert registry.schema_version == 2

    # Migrating to an already-current version is a no-op.
    assert registry.migrate_to(2) == []
    assert registry.migrations() == []


def test_corrupted_registry_starts_fresh(tmp_path):
    path = ProviderRegistry(tmp_path).path
    path.write_text("{not valid json", encoding="utf-8")

    registry = ProviderRegistry(tmp_path)
    assert registry.schema_version == 2
    assert registry.list_providers() == []


def test_summary_shape(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("a", category=ProviderCategory.PERMANENT_FREE))
    registry.register_provider(_provider("b", category=ProviderCategory.PAID))

    summary = registry.summary()
    assert summary["schema_version"] == 2
    assert summary["provider_count"] == 2
    assert summary["by_category"][ProviderCategory.PERMANENT_FREE] == 1
    assert summary["by_category"][ProviderCategory.PAID] == 1
    assert summary["by_verification_status"][VerificationStatus.UNVERIFIED] == 2
    assert summary["auto_routable_count"] == 0


def test_quota_remaining_none_is_not_invented(tmp_path):
    quota = ProviderQuota(daily_limit=100, remaining=None)
    assert quota.remaining is None
    assert quota.to_dict()["remaining"] is None

    restored = ProviderQuota.from_dict(quota.to_dict())
    assert restored.remaining is None

    estimate = ProviderQuota(remaining=50, remaining_is_estimate=True)
    assert estimate.remaining_is_estimate is True


def test_record_to_and_from_dict_round_trip(tmp_path):
    rate = ModelRateLimit(requests_per_minute=60, tokens_per_minute=120_000)
    quota = ProviderQuota(monthly_limit=1_000_000, remaining=900_000, remaining_is_estimate=True)
    model = ModelRecord(
        model_id="m-1", name="Model One", context_window=32768,
        capabilities=["chat", "streaming"], free_tier_eligible=True,
        rate_limits=rate, known_limitations=["no system prompt"],
        verified=True, provenance=["https://example.com/provider#models"],
    )
    record = ProviderRecord(
        provider_id="rt", name="RoundTrip", category=ProviderCategory.FREE_WITH_ACCOUNT,
        api_base_url="https://api.example.com/v1", api_protocol=ApiProtocol.OPENAI,
        auth_requirements=["api-key"], models={"m-1": model},
        streaming_support=True, tool_calling_support=True,
        free_tier_classification=ProviderCategory.FREE_WITH_ACCOUNT,
        rate_limits=rate, quota=quota,
        geographic_restrictions=["US"], account_required=True,
        terms_of_service_url="https://example.com/tos",
        privacy_policy_url="https://example.com/privacy",
        last_verification_timestamp=datetime.now(UTC).isoformat(),
        verification_status=VerificationStatus.VERIFIED,
        health_status=HealthStatus.HEALTHY,
        known_limitations=["rate-limited"],
        enabled=True, auto_routable=True,
        provenance=["https://example.com/provider"], discovered_at=datetime.now(UTC).isoformat(),
    )

    registry = ProviderRegistry(tmp_path)
    registry.register_provider(record)

    restored = registry.get_provider("rt")
    assert restored is not None
    expected = record.to_dict()
    actual = restored.to_dict()
    for key in ("updated_at", "discovered_at"):
        assert actual[key]  # persisted as a non-empty timestamp
        del expected[key]
        del actual[key]
    assert actual == expected
    assert restored.models["m-1"].verified is True
    assert restored.models["m-1"].provenance == ["https://example.com/provider#models"]
    assert restored.quota.remaining_is_estimate is True
    assert restored.provenance == ["https://example.com/provider"]
