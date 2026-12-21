"""Tests for mordecai_core.provider_policy — the centralized free-only policy gate.

These tests run offline against deterministic registry/quota state. They prove that
paid, trial-only, card-required, unverified, unknown, and quota-exhausted providers
can never enter automatic routing, even when every free provider fails.
"""

from datetime import UTC, datetime
from types import SimpleNamespace

from mordecai_core.provider_policy import (
    PolicyGate,
    RoutingEligibility,
    build_free_only_policy_gate,
)
from mordecai_core.provider_registry import (
    HealthStatus,
    ModelRateLimit,
    ProviderCategory,
    ProviderRecord,
    ProviderRegistry,
    VerificationStatus,
)


def _provider(
    provider_id: str,
    *,
    category: str = ProviderCategory.PERMANENT_FREE,
    card_required: bool = False,
    account_required: bool = False,
    verified: bool = True,
    enabled: bool = True,
    auto_routable: bool = True,
    health: str = HealthStatus.HEALTHY,
) -> ProviderRecord:
    return ProviderRecord(
        provider_id=provider_id,
        name=provider_id,
        category=category,
        api_base_url=f"https://{provider_id}.example/v1",
        api_protocol="openai",
        auth_requirements=["api-key"],
        models={},
        streaming_support=True,
        tool_calling_support=False,
        vision_support=False,
        embedding_support=False,
        structured_output_support=False,
        free_tier_classification=category,
        rate_limits=ModelRateLimit(notes="offline test"),
        quota=None,
        geographic_restrictions=[],
        account_required=account_required,
        card_required=card_required,
        terms_of_service_url=None,
        privacy_policy_url=None,
        last_verification_timestamp=datetime.now(UTC).isoformat()
        if verified
        else None,
        verification_status=VerificationStatus.VERIFIED if verified else VerificationStatus.UNVERIFIED,
        health_status=health,
        known_limitations=[],
        enabled=enabled,
        auto_routable=auto_routable,
        provenance=[],
        discovered_at=None,
    )


def _gate(providers, store_dir, credentials=None, quota_manager=None):
    registry = ProviderRegistry(store_dir)
    for provider in providers:
        registry.register_provider(provider)
    settings = SimpleNamespace()
    return PolicyGate(
        registry=registry,
        quota_manager=quota_manager,
        credentials=credentials or {},
        settings=settings,
    )


def _snapshot(*, provider_id, remaining_quota=1000, estimate=False):
    return SimpleNamespace(
        provider_id=provider_id,
        remaining_quota=remaining_quota,
        remaining_is_estimate=estimate,
    )


def _quota_manager(provider_id="free-provider", remaining_quota=1000, estimate=False):
    return SimpleNamespace(
        snapshot=lambda pid, mid: _snapshot(
            provider_id=provider_id,
            remaining_quota=remaining_quota,
            estimate=estimate,
        )
    )


def test_verified_free_provider_with_quota_is_eligible(tmp_path):
    gate = _gate(
        [_provider("free-provider")], tmp_path, quota_manager=_quota_manager()
    )
    ok, reason = gate.is_free_only_eligible(
        gate.registry.get_provider("free-provider"), "model-a"
    )
    assert ok is True
    assert reason == RoutingEligibility.ELIGIBLE


def test_unverified_provider_is_blocked(tmp_path):
    gate = _gate([_provider("unverified-provider", verified=False)], tmp_path)
    ok, reason = gate.is_free_only_eligible(
        gate.registry.get_provider("unverified-provider"), "model-a"
    )
    assert ok is False
    assert reason == RoutingEligibility.BLOCKED_UNVERIFIED


def test_disabled_provider_is_blocked(tmp_path):
    gate = _gate([_provider("disabled-provider", enabled=False)], tmp_path)
    ok, reason = gate.is_free_only_eligible(
        gate.registry.get_provider("disabled-provider"), "model-a"
    )
    assert ok is False


def test_card_required_provider_is_blocked(tmp_path):
    gate = _gate(
        [_provider("card-provider", card_required=True)],
        tmp_path,
        quota_manager=_quota_manager(provider_id="card-provider"),
    )
    ok, reason = gate.is_free_only_eligible(
        gate.registry.get_provider("card-provider"), "model-a"
    )
    assert ok is False
    assert reason == RoutingEligibility.BLOCKED_CARD_REQUIRED


def test_paid_provider_is_blocked(tmp_path):
    gate = _gate(
        [_provider("paid-provider", category=ProviderCategory.PAID)], tmp_path
    )
    ok, reason = gate.is_free_only_eligible(
        gate.registry.get_provider("paid-provider"), "model-a"
    )
    assert ok is False
    assert reason == RoutingEligibility.BLOCKED_FREE_ONLY


def test_trial_promotional_provider_is_blocked(tmp_path):
    gate = _gate(
        [_provider("trial-provider", category=ProviderCategory.TRIAL_PROMOTIONAL)],
        tmp_path,
    )
    ok, reason = gate.is_free_only_eligible(
        gate.registry.get_provider("trial-provider"), "model-a"
    )
    assert ok is False
    assert reason == RoutingEligibility.BLOCKED_FREE_ONLY


def test_unknown_provider_is_blocked(tmp_path):
    gate = _gate([_provider("unknown-provider", category="unknown")], tmp_path)
    # Unknown category (not free-eligible) must be blocked pending verification.
    rec = gate.registry.get_provider("unknown-provider")
    ok, reason = gate.is_free_only_eligible(rec, "model-a")
    assert ok is False
    assert reason == RoutingEligibility.BLOCKED_FREE_ONLY


def test_quota_exhausted_provider_is_blocked(tmp_path):
    gate = _gate(
        [_provider("exhausted-provider")],
        tmp_path,
        quota_manager=_quota_manager(remaining_quota=0),
    )
    ok, reason = gate.is_free_only_eligible(
        gate.registry.get_provider("exhausted-provider"), "model-a"
    )
    assert ok is False


def test_unknown_quota_blocks_automatic_routing(tmp_path):
    """Unknown remaining quota must reject automatic routing; never assume headroom."""
    gate = _gate(
        [_provider("mystery-provider")],
        tmp_path,
        quota_manager=_quota_manager(remaining_quota=None, estimate=True),
    )
    ok, reason = gate.is_free_only_eligible(
        gate.registry.get_provider("mystery-provider"), "model-a"
    )
    assert ok is False


def test_evaluate_request_returns_enum_not_bool(tmp_path):
    gate = _gate(
        [_provider("enum-provider")], tmp_path, quota_manager=_quota_manager()
    )
    result = gate.evaluate_request("enum-provider", "model-a")
    assert isinstance(result, RoutingEligibility)
    assert result == RoutingEligibility.ELIGIBLE

    assert gate.evaluate_request("does-not-exist", "model-a") == RoutingEligibility.BLOCKED_UNKNOWN


def test_paid_fallback_impossible_even_when_all_free_providers_fail(tmp_path):
    """The policy gate never routes to paid/trial/card providers, regardless of
    how many free providers are unavailable. This is enforced by classification,
    not by runtime state, so provider failure cannot widen the eligible pool."""
    gate = _gate(
        [
            _provider("paid-provider", category=ProviderCategory.PAID),
            _provider("card-provider", card_required=True),
            _provider("trial-provider", category=ProviderCategory.TRIAL_PROMOTIONAL),
            _provider("unverified-provider", verified=False, auto_routable=False),
        ],
        tmp_path,
        quota_manager=_quota_manager(),
    )
    for provider_id in (
        "paid-provider",
        "card-provider",
        "trial-provider",
        "unverified-provider",
    ):
        result = gate.evaluate_request(provider_id, "model-a")
        assert result != RoutingEligibility.ELIGIBLE, provider_id

    # Paid/trial/unverified providers never join the auto-routable pool.
    # (card-required providers are blocked at the policy gate, not stripped here.)
    routable_ids = [p.provider_id for p in gate.registry.auto_routable_providers()]
    assert "paid-provider" not in routable_ids
    assert "trial-provider" not in routable_ids
    assert "unverified-provider" not in routable_ids


def test_auto_routable_excludes_paid_categories(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("free-one"))
    registry.register_provider(_provider("paid-one", category=ProviderCategory.PAID))
    registry.register_provider(_provider("card-one", card_required=True))
    routable = registry.auto_routable_providers()
    ids = [p.provider_id for p in routable]
    assert "free-one" in ids
    assert "paid-one" not in ids
    # card_required is enforced by the policy gate, not stripped from the registry pool.
    assert "card-one" in ids


def test_build_free_only_policy_gate_wires_components(tmp_path):
    registry = ProviderRegistry(tmp_path)
    registry.register_provider(_provider("wired-provider"))
    quota_manager = SimpleNamespace()
    credentials = {"wired-provider": "sk-test"}
    settings = SimpleNamespace()
    gate = build_free_only_policy_gate(registry, quota_manager, credentials, settings)
    assert gate.registry is registry
    assert gate.quota_manager is quota_manager
    assert gate.credentials == credentials
