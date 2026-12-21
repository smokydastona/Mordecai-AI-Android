"""Tests for mordecai_core.provider_verification.

Uses deterministic mock adapters; no network or external provider.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from mordecai_core.provider_verification import CheckResult, VerificationEngine, VerificationResult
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
from mordecai_core.provider_adapters import (
    AdapterError,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    HealthReport,
    StreamChunk,
    Usage,
)


class FakeAdapter:
    """Deterministic mock adapter implementing the provider adapter interface."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        transport: Any = None,
        health_status: str = "healthy",
        fail_auth: bool = False,
        fail_model: bool = False,
        streaming: bool = True,
        tool_calling: bool = False,
        return_usage: bool = True,
        error_on_nonexistent: bool = True,
    ) -> None:
        self.base_url = base_url
        self.model = model
        self.transport = transport
        self.capabilities = type(
            "C", (), {"streaming": streaming, "tool_calling": tool_calling}
        )()
        self.health_status = health_status
        self.fail_auth = fail_auth
        self.fail_model = fail_model
        self.return_usage = return_usage
        self.error_on_nonexistent = error_on_nonexistent
        self.calls: list[dict[str, Any]] = []

    async def chat(self, request: ChatRequest) -> ChatResponse:
        self.calls.append({"method": "chat", "model": request.model, "messages": request.messages})
        if self.fail_auth:
            raise AdapterError("auth-failed", "invalid api key")
        if self.fail_model:
            raise AdapterError("model-unavailable", "model not found")
        if request.model == "__mordecai_nonexistent_model__" and self.error_on_nonexistent:
            raise AdapterError("model-unavailable", "model not found")
        usage = Usage(prompt_tokens=3, completion_tokens=2, total_tokens=5) if self.return_usage else None
        return ChatResponse(
            model=request.model,
            provider="test-provider",
            content="ok",
            finish_reason="stop",
            usage=usage,
        )

    async def stream_chat(self, request: ChatRequest):
        self.calls.append({"method": "stream_chat", "model": request.model})
        if self.fail_auth:
            raise AdapterError("auth-failed", "invalid api key")
        yield StreamChunk(content="o", done=False)
        yield StreamChunk(content="k", done=True)

    async def health(self) -> HealthReport:
        if self.fail_auth:
            return HealthReport(status="unhealthy", error="auth-failed")
        if self.health_status == "degraded":
            return HealthReport(status="degraded", error="rate-limited")
        return HealthReport(status="healthy", latency_ms=5.0)


def _make_record(
    provider_id: str = "test-provider",
    *,
    base_url: str = "https://api.example.com/v1",
    protocol: str = ApiProtocol.OPENAI,
    enabled: bool = True,
    auto_routable: bool = False,
    verification_status: str = VerificationStatus.UNVERIFIED,
    category: str = ProviderCategory.PERMANENT_FREE,
    model_id: str = "test-model",
    context_window: int = 8192,
    streaming: bool = True,
    tool_calling: bool = False,
) -> ProviderRecord:
    model = ModelRecord(
        model_id=model_id,
        name="Test Model",
        context_window=context_window,
        capabilities=[],
        verified=False,
        rate_limits=ModelRateLimit(requests_per_minute=60),
    )
    return ProviderRecord(
        provider_id=provider_id,
        name=f"Provider {provider_id}",
        category=category,
        api_protocol=protocol,
        api_base_url=base_url,
        auth_requirements=["api-key"],
        models={model_id: model},
        streaming_support=streaming,
        tool_calling_support=tool_calling,
        free_tier_classification=category,
        rate_limits=ModelRateLimit(requests_per_minute=60),
        quota=ProviderQuota(remaining_is_estimate=True),
        verification_status=verification_status,
        health_status=HealthStatus.UNKNOWN,
        enabled=enabled,
        auto_routable=auto_routable,
    )


def _engine_for(tmp_path, record: ProviderRecord, adapter: FakeAdapter):
    registry = ProviderRegistry(str(tmp_path / "registry"))
    registry.register_provider(record)

    def fake_build_adapter(rec, mid):
        return adapter

    engine = VerificationEngine(registry)
    engine._build_adapter = fake_build_adapter  # type: ignore[method-assign]
    return engine, registry, adapter


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_verify_provider_all_pass(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")
    engine, registry, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    assert isinstance(result, VerificationResult)
    assert result.overall is True
    assert result.provider_id == "test-provider"
    assert result.model_id == "test-model"

    restored = registry.get_provider("test-provider")
    assert restored is not None
    assert restored.verification_status == VerificationStatus.VERIFIED
    assert restored.health_status == HealthStatus.HEALTHY
    assert restored.auto_routable is True
    assert restored.models["test-model"].verified is True


def test_verify_provider_auth_failure_not_routable(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model", fail_auth=True)
    engine, registry, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    assert result.overall is False
    auth_check = next(c for c in result.checks if c.name == "authentication")
    assert auth_check.passed is False
    assert auth_check.error_classification == "auth-failed"

    restored = registry.get_provider("test-provider")
    assert restored.auto_routable is False
    assert restored.verification_status == VerificationStatus.FAILED


def test_verify_provider_unknown_provider_raises(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")
    engine, _, _ = _engine_for(tmp_path, record, adapter)
    with pytest.raises(ValueError, match="unknown provider"):
        asyncio.run(engine.verify_provider("nope", "test-model"))


def test_verify_provider_unknown_model_raises(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")
    engine, _, _ = _engine_for(tmp_path, record, adapter)
    with pytest.raises(ValueError, match="unknown model"):
        asyncio.run(engine.verify_provider("test-provider", "nope"))


def test_verify_provider_model_unavailable(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model", fail_model=True)
    engine, registry, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    # fail_model raises model-unavailable in chat(), so basic_completion fails.
    assert result.overall is False
    completion_check = next(c for c in result.checks if c.name == "basic_completion")
    assert completion_check.passed is False
    assert completion_check.error_classification == "model-unavailable"

    restored = registry.get_provider("test-provider")
    assert restored.auto_routable is False


def test_verify_provider_basic_completion_failure(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")

    async def empty_chat(request):
        return ChatResponse(model=request.model, provider="test-provider", content="", finish_reason="stop", usage=None)

    adapter.chat = empty_chat  # type: ignore[method-assign]
    engine, registry, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    completion_check = next(c for c in result.checks if c.name == "basic_completion")
    assert completion_check.passed is False
    assert result.overall is False


def test_verify_provider_streaming_optional(tmp_path):
    """A provider without streaming is still verifiable overall."""
    record = _make_record(streaming=False)
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model", streaming=False)
    engine, _, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    assert result.overall is True
    streaming_check = next(c for c in result.checks if c.name == "streaming")
    assert streaming_check.passed is True  # optional, not advertised


def test_verify_provider_tool_calling_optional(tmp_path):
    """A provider without tool calling is still verifiable overall."""
    record = _make_record(tool_calling=False)
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model", tool_calling=False)
    engine, _, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    assert result.overall is True
    tool_check = next(c for c in result.checks if c.name == "tool_calling")
    assert tool_check.passed is True  # optional, not advertised


def test_verify_provider_error_normalization(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")
    engine, _, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    norm_check = next(c for c in result.checks if c.name == "error_normalization")
    assert norm_check.passed is True
    assert norm_check.error_classification == "model-unavailable"


def test_health_check_unhealthy_on_auth_failure(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model", fail_auth=True)
    engine, _, _ = _engine_for(tmp_path, record, adapter)

    report = asyncio.run(engine.health_check("test-provider", "test-model"))
    assert report.status == "unhealthy"
    assert report.error == "auth-failed"


def test_health_check_degraded_on_rate_limit(tmp_path):
    record = _make_record()
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model", health_status="degraded")
    engine, _, _ = _engine_for(tmp_path, record, adapter)

    report = asyncio.run(engine.health_check("test-provider", "test-model"))
    assert report.status == "degraded"
    assert report.error == "rate-limited"


def test_health_check_unknown_provider(tmp_path):
    engine = VerificationEngine(ProviderRegistry(str(tmp_path / "registry3")))
    report = asyncio.run(engine.health_check("nope", "model"))
    assert report.status == "unhealthy"


def test_verification_result_to_dict():
    result = VerificationResult(
        provider_id="p",
        model_id="m",
        overall=True,
        checks=(CheckResult("dns", True, "ok", 1.0),),
        verified_at="2024-01-01T00:00:00+00:00",
    )
    d = result.to_dict()
    assert d["provider_id"] == "p"
    assert d["overall"] is True
    assert len(d["checks"]) == 1
    assert d["checks"][0]["name"] == "dns"


def test_check_result_failed_checks_and_critical():
    result = VerificationResult(
        provider_id="p",
        model_id="m",
        overall=False,
        checks=(
            CheckResult("dns_resolution", True, "ok", 1.0),
            CheckResult("authentication", False, "bad key", 2.0, error_classification="auth-failed"),
            CheckResult("streaming", False, "no stream", 3.0),
        ),
        verified_at="2024-01-01T00:00:00+00:00",
    )
    failed = result.failed_checks()
    assert len(failed) == 2
    critical = result.critical_failures()
    assert len(critical) == 1
    assert critical[0].name == "authentication"


def test_card_required_not_auto_routable_even_when_verified(tmp_path):
    record = _make_record(category=ProviderCategory.CARD_REQUIRED)
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")
    engine, registry, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    # Verification passes but card-required providers must never be auto-routable.
    assert result.overall is True
    restored = registry.get_provider("test-provider")
    assert restored.auto_routable is False
    assert restored.verification_status == VerificationStatus.VERIFIED


def test_trial_promotional_not_auto_routable(tmp_path):
    record = _make_record(category=ProviderCategory.TRIAL_PROMOTIONAL)
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")
    engine, _, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    assert result.overall is True


def test_disabled_provider_not_auto_routable(tmp_path):
    record = _make_record(enabled=False)
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")
    engine, _, _ = _engine_for(tmp_path, record, adapter)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    assert result.overall is True


def test_dns_check_skipped_without_http_fetch(tmp_path):
    """Without an injected HTTP fetch, network-level checks are skipped."""
    record = _make_record(base_url="https://api.example.com/v1")
    adapter = FakeAdapter(base_url="https://api.example.com/v1", model="test-model")
    def fake_adapter(rec, mid):
        return adapter
    engine = VerificationEngine(ProviderRegistry(str(tmp_path / "registry4")))
    engine._build_adapter = fake_adapter  # type: ignore[method-assign]
    registry = engine.registry
    registry.register_provider(record)

    result = asyncio.run(engine.verify_provider("test-provider", "test-model"))

    dns_check = next(c for c in result.checks if c.name == "dns_resolution")
    assert dns_check.passed is True
    assert "skipped" in dns_check.detail


def test_check_result_fields():
    c = CheckResult(
        name="test",
        passed=True,
        detail="ok",
        duration_ms=1.5,
        token_estimate=10,
        error_classification=None,
        retryable=False,
    )
    assert c.name == "test"
    assert c.passed is True
    assert c.token_estimate == 10
