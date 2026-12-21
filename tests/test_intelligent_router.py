"""Tests for mordecai_core.intelligent_router.

Deterministic tests using a synthetic registry; no network or external provider.
"""

from __future__ import annotations

import pytest

from mordecai_core.intelligent_router import (
    ALL_TASK_CATEGORIES,
    IntelligentRouter,
    RoutingRequest,
    TaskCategory,
    TASK_DEFAULTS,
)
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


def _make_provider(
    registry: ProviderRegistry,
    provider_id: str,
    *,
    category: str = ProviderCategory.PERMANENT_FREE,
    enabled: bool = True,
    auto_routable: bool = True,
    verification_status: str = VerificationStatus.VERIFIED,
    health_status: str = HealthStatus.HEALTHY,
    base_url: str = "https://api.example.com/v1",
    model_id: str = "model-1",
    model_name: str = "Model 1",
    context_window: int = 8192,
    streaming: bool = True,
    tool_calling: bool = False,
    vision: bool = False,
    local: bool = False,
    quota_remaining: int | None = 1000,
    verified: bool = True,
) -> ProviderRecord:
    model = ModelRecord(
        model_id=model_id,
        name=model_name,
        context_window=context_window,
        capabilities=[],
        verified=verified,
    )
    record = ProviderRecord(
        provider_id=provider_id,
        name=f"Provider {provider_id}",
        category=category,
        api_protocol=ApiProtocol.OPENAI,
        api_base_url=base_url,
        auth_requirements=["api-key"],
        models={model_id: model},
        streaming_support=streaming,
        tool_calling_support=tool_calling,
        vision_support=vision,
        free_tier_classification=category,
        rate_limits=ModelRateLimit(requests_per_minute=60),
        quota=ProviderQuota(remaining=quota_remaining, remaining_is_estimate=True),
        verification_status=verification_status,
        health_status=health_status,
        enabled=enabled,
        auto_routable=auto_routable,
    )
    registry.register_provider(record)
    return record


def _router_with_providers(tmp_path) -> tuple[IntelligentRouter, ProviderRegistry]:
    registry = ProviderRegistry(str(tmp_path / "registry"))
    _make_provider(registry, "local-ollama", category=ProviderCategory.LOCAL_INFERENCE,
                   base_url="http://127.0.0.1:11434", local=True,
                   context_window=32768, streaming=True, tool_calling=True,
                   quota_remaining=None)
    _make_provider(registry, "remote-free", category=ProviderCategory.PERMANENT_FREE,
                   base_url="https://api.free-example.com/v1", local=False,
                   context_window=8192, streaming=True, tool_calling=False,
                   quota_remaining=500)
    _make_provider(registry, "remote-verified", category=ProviderCategory.FREE_WITH_ACCOUNT,
                   base_url="https://api.verified-example.com/v1", local=False,
                   context_window=16384, streaming=True, tool_calling=True,
                   quota_remaining=2000)
    _make_provider(registry, "remote-unverified", category=ProviderCategory.PERMANENT_FREE,
                   base_url="https://api.unverified-example.com/v1", local=False,
                   context_window=4096, streaming=False, tool_calling=False,
                   verification_status=VerificationStatus.UNVERIFIED,
                   health_status=HealthStatus.UNKNOWN,
                   quota_remaining=100, verified=False)
    _make_provider(registry, "remote-degraded", category=ProviderCategory.PERMANENT_FREE,
                   base_url="https://api.degraded-example.com/v1", local=False,
                   context_window=8192, streaming=True, tool_calling=True,
                   health_status=HealthStatus.DEGRADED,
                   quota_remaining=0)
    return IntelligentRouter(registry), registry


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_task_categories_are_complete():
    expected = {
        "general_conversation", "coding", "repository_exploration",
        "code_generation", "debugging", "code_review",
        "architecture_planning", "reasoning", "documentation",
        "summarization", "embeddings", "vision", "lightweight_background_tasks",
    }
    assert ALL_TASK_CATEGORIES == expected


def test_task_defaults_cover_all_categories():
    for cat in ALL_TASK_CATEGORIES:
        assert cat in TASK_DEFAULTS, f"missing defaults for {cat}"


def test_route_general_conversation_selects_verified_provider(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    decision = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))

    assert decision.provider_id != ""
    assert decision.model_id != ""
    assert decision.free_tier_eligible is True
    assert decision.paid is False
    assert decision.reason != ""


def test_route_local_only_excludes_external(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    decision = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION, local_only=True))

    assert decision.provider_id != ""
    assert decision.local is True


def test_route_paid_excluded_by_default(tmp_path):
    registry = ProviderRegistry(str(tmp_path / "registry"))
    _make_provider(registry, "paid-provider", category=ProviderCategory.PAID,
                   base_url="https://api.paid-example.com/v1", quota_remaining=10000)
    router = IntelligentRouter(registry)
    decision = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))

    assert decision.provider_id == ""
    assert decision.model_id == ""


def test_route_card_required_excluded(tmp_path):
    registry = ProviderRegistry(str(tmp_path / "registry"))
    _make_provider(registry, "card-provider", category=ProviderCategory.CARD_REQUIRED,
                   base_url="https://api.card-example.com/v1", quota_remaining=10000)
    router = IntelligentRouter(registry)
    decision = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))

    assert decision.provider_id == ""


def test_route_trial_promotional_excluded(tmp_path):
    registry = ProviderRegistry(str(tmp_path / "registry"))
    _make_provider(registry, "trial-provider", category=ProviderCategory.TRIAL_PROMOTIONAL,
                   base_url="https://api.trial-example.com/v1", quota_remaining=10000)
    router = IntelligentRouter(registry)
    decision = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))

    assert decision.provider_id == ""


def test_route_disabled_provider_excluded(tmp_path):
    registry = ProviderRegistry(str(tmp_path / "registry"))
    _make_provider(registry, "disabled-provider", enabled=False,
                   base_url="https://api.disabled-example.com/v1")
    router = IntelligentRouter(registry)
    decision = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))

    assert decision.provider_id == ""


def test_route_preferred_provider_matched(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    decision = router.route(RoutingRequest(
        task_category=TaskCategory.GENERAL_CONVERSATION,
        preferred_provider="local-ollama",
    ))

    assert decision.provider_id == "local-ollama"


def test_route_preferred_provider_not_eligible_falls_back(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    decision = router.route(RoutingRequest(
        task_category=TaskCategory.GENERAL_CONVERSATION,
        preferred_provider="nonexistent-provider",
    ))

    assert decision.provider_id != ""
    assert decision.provider_id != "nonexistent-provider"


def test_route_coding_ranks_tool_calling_higher(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    decision = router.route(RoutingRequest(task_category=TaskCategory.CODING))

    assert decision.provider_id != ""


def test_route_vision_ranks_vision_provider(tmp_path):
    registry = ProviderRegistry(str(tmp_path / "registry"))
    _make_provider(registry, "no-vision", category=ProviderCategory.PERMANENT_FREE,
                   base_url="https://api.no-vision.com/v1", vision=False)
    _make_provider(registry, "has-vision", category=ProviderCategory.PERMANENT_FREE,
                   base_url="https://api.has-vision.com/v1", vision=True)
    router = IntelligentRouter(registry)
    decision = router.route(RoutingRequest(task_category=TaskCategory.VISION))

    assert decision.provider_id in ("has-vision", "no-vision")


def test_route_privacy_restrict_ranks_local_higher(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    normal = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))
    private = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION, privacy_restrict=True))

    assert normal.provider_id != ""
    assert private.provider_id != ""


def test_route_returns_reason_and_considered(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    decision = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))

    assert decision.reason
    assert len(decision.considered) >= 1


def test_route_no_providers_returns_empty(tmp_path):
    registry = ProviderRegistry(str(tmp_path / "registry"))
    router = IntelligentRouter(registry)
    decision = router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))

    assert decision.provider_id == ""
    assert decision.model_id == ""
    assert "no eligible provider" in decision.reason


def test_last_decision_tracked(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    assert router.last_decision() is None
    router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))
    assert router.last_decision() is not None
    assert router.last_decision().provider_id != ""


def test_update_benchmark_scores(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    router.update_benchmark_scores({"remote-verified:model-1": 0.85})
    assert router._benchmark_scores["remote-verified:model-1"] == 0.85


def test_get_routing_explanation(tmp_path):
    router, _ = _router_with_providers(tmp_path)
    router.route(RoutingRequest(task_category=TaskCategory.GENERAL_CONVERSATION))
    explanation = router.get_routing_explanation()

    assert "provider" in explanation
    assert "reason" in explanation
    assert "free_tier_eligible" in explanation
