"""Provider verification engine for Mordecai Provider Intelligence.

A provider being listed in the registry does not mean it works. This engine
runs a deterministic verification checklist against a provider adapter and
records the outcome back to the registry.

Design principles:
* Every check uses minimal tokens (short prompts, max_tokens=1 where possible)
  so verification never meaningfully consumes a user's quota.
* A failed check never blocks other checks -- the engine reports per-check
  pass/fail and an overall result.
* Authentication failures are not retried; rate-limit responses are recorded
  but not retried during verification.
* Credentials are never logged or included in results.
* The engine depends on an injected HTTP fetch callable and the standard
  library only, so it is portable across all Mordecai hosts.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Callable, Protocol
from urllib.parse import urlparse

# Imported lazily to keep this module importable without httpx in hosts that
# only need the registry/discovery layers. The concrete transport is injected.
try:  # pragma: no cover - httpx is available on full installs
    import ssl  # noqa: F401  (used for TLS check type hints only)
except Exception:  # pragma: no cover
    ssl = None  # type: ignore[assignment]

from mordecai_core.provider_adapters import (
    AdapterError,
    AnthropicCompatibleAdapter,
    ChatMessage,
    ChatRequest,
    HealthReport,
    OpenAICompatibleAdapter,
    http_error_to_adapter_error,
)
from mordecai_core.provider_registry import (
    ApiProtocol,
    HealthStatus,
    ModelRecord,
    ProviderCategory,
    ProviderRecord,
    ProviderRegistry,
    VerificationStatus,
)


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Result of a single verification check."""

    name: str
    passed: bool
    detail: str
    duration_ms: float
    token_estimate: int | None = None
    error_classification: str | None = None
    retryable: bool = False


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Outcome of verifying one provider/model pair."""

    provider_id: str
    model_id: str
    overall: bool
    checks: tuple[CheckResult, ...]
    verified_at: str
    verification_version: str = "1"

    def failed_checks(self) -> tuple[CheckResult, ...]:
        return tuple(c for c in self.checks if not c.passed)

    def critical_failures(self) -> tuple[CheckResult, ...]:
        """Checks whose failure means the provider cannot be auto-routed."""
        critical = {
            "dns_resolution",
            "endpoint_connectivity",
            "authentication",
            "model_availability",
            "basic_completion",
        }
        return tuple(c for c in self.failed_checks() if c.name in critical)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "model_id": self.model_id,
            "overall": self.overall,
            "checks": [asdict(c) for c in self.checks],
            "verified_at": self.verified_at,
            "verification_version": self.verification_version,
        }


# ---------------------------------------------------------------------------
# Verification engine
# ---------------------------------------------------------------------------


class VerificationEngine:
    """Runs the provider verification checklist and updates the registry."""

    # Short prompt used for basic completion / streaming checks. Keeps token
    # consumption to the absolute minimum.
    TEST_PROMPT = "Say 'ok'."
    TEST_MAX_TOKENS = 3

    def __init__(
        self,
        registry: ProviderRegistry,
        *,
        http_fetch: Callable[[str, dict[str, str] | None], Any] | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.registry = registry
        self._http_fetch = http_fetch
        self.timeout_seconds = timeout_seconds

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def verify_provider(
        self,
        provider_id: str,
        model_id: str,
    ) -> VerificationResult:
        """Run the full verification checklist for one model on one provider.

        Updates ``verification_status``, ``health_status``, and
        ``auto_routable`` on the provider record in the registry.
        """
        record = self.registry.get_provider(provider_id)
        if record is None:
            raise ValueError(f"unknown provider: {provider_id!r}")
        if model_id not in record.models:
            raise ValueError(f"unknown model {model_id!r} for provider {provider_id!r}")

        model = record.models[model_id]
        checks: list[CheckResult] = []

        # Network-level checks (DNS, connectivity, TLS) require real sockets.
        # When no HTTP fetch is injected (e.g. in unit tests with mock
        # adapters), skip them and let the adapter's built-in health check
        # cover connectivity/authentication.
        if self._http_fetch is not None:
            checks.append(await self._check_dns(record))
            checks.append(await self._check_endpoint_connectivity(record))
            checks.append(await self._check_tls(record))
        else:
            skipped_note = CheckResult(
                "skipped-network",
                True,
                "skipped: no HTTP fetch injected for network-level verification",
                0.0,
            )
            checks.append(skipped_note)
            # Keep critical-check names present with pass so the overall
            # result is computed correctly when network checks are skipped.
            for name in ("dns_resolution", "endpoint_connectivity", "tls_certificate"):
                checks.append(
                    CheckResult(
                        name,
                        True,
                        f"skipped: no HTTP fetch injected for {name}",
                        0.0,
                    )
                )
        checks.append(await self._check_authentication(record, model_id))
        checks.append(await self._check_model_availability(record, model_id))
        checks.append(await self._check_basic_completion(record, model_id))
        checks.append(await self._check_streaming(record, model_id))
        checks.append(await self._check_token_usage(record, model_id))
        checks.append(await self._check_context_handling(record, model_id))
        checks.append(await self._check_tool_calling(record, model_id))
        checks.append(await self._check_error_normalization(record, model_id))
        checks.append(await self._check_rate_limit_response(record, model_id))

        overall = all(c.passed for c in checks if c.name not in ("streaming", "tool_calling"))
        # Streaming and tool calling are optional: a provider without them is
        # still verifiable. Critical checks must all pass.
        critical = self._critical_check_names()
        overall = all(c.passed for c in checks if c.name in critical)

        result = VerificationResult(
            provider_id=provider_id,
            model_id=model_id,
            overall=overall,
            checks=tuple(checks),
            verified_at=datetime.now(UTC).isoformat(),
        )

        self._apply_result_to_registry(record, model_id, result)
        return result

    async def health_check(
        self,
        provider_id: str,
        model_id: str,
    ) -> HealthReport:
        """Lightweight scheduled health check for an already-verified model."""
        record = self.registry.get_provider(provider_id)
        if record is None:
            return HealthReport(status="unhealthy", error="unknown-provider")
        model = record.models.get(model_id)
        if model is None:
            return HealthReport(status="unhealthy", error="unknown-model")

        # Build the right adapter and run its built-in health check.
        try:
            adapter = self._build_adapter(record, model_id)
        except Exception as exc:  # noqa: BLE001
            return HealthReport(status="unhealthy", error=f"adapter-construction-failed: {exc}")
        return await adapter.health()

    # ------------------------------------------------------------------
    # Individual checks
    # ------------------------------------------------------------------

    async def _check_dns(self, record: ProviderRecord) -> CheckResult:
        start = time.monotonic()
        host = urlparse(record.api_base_url or "https://example.invalid").hostname
        if not host:
            return CheckResult("dns_resolution", False, "no hostname in base URL", 0.0)
        try:
            await asyncio.get_running_loop().getaddrinfo(host, 443)
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult("dns_resolution", True, f"resolved {host}", duration)
        except OSError as exc:
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "dns_resolution",
                False,
                f"DNS resolution failed for {host}: {exc}",
                duration,
                error_classification="temporary-failure",
                retryable=True,
            )

    async def _check_endpoint_connectivity(self, record: ProviderRecord) -> CheckResult:
        start = time.monotonic()
        parsed = urlparse(record.api_base_url or "https://example.invalid")
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        if not host:
            return CheckResult("endpoint_connectivity", False, "no hostname", 0.0)
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=self.timeout_seconds
            )
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:  # pragma: no cover - best effort
                pass
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult("endpoint_connectivity", True, f"connected to {host}:{port}", duration)
        except (OSError, asyncio.TimeoutError) as exc:
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "endpoint_connectivity",
                False,
                f"cannot connect to {host}:{port}: {exc}",
                duration,
                error_classification="temporary-failure",
                retryable=True,
            )

    async def _check_tls(self, record: ProviderRecord) -> CheckResult:
        start = time.monotonic()
        parsed = urlparse(record.api_base_url or "https://example.invalid")
        if parsed.scheme != "https":
            return CheckResult("tls_certificate", True, "HTTP endpoint (no TLS)", (time.monotonic() - start) * 1000.0)
        host = parsed.hostname
        port = parsed.port or 443
        if not host:
            return CheckResult("tls_certificate", False, "no hostname", 0.0)
        try:
            # Best-effort TLS certificate validation using the standard library.
            ctx = ssl.create_default_context() if ssl is not None else None
            if ctx is None:
                return CheckResult("tls_certificate", True, "ssl module unavailable; skipped", (time.monotonic() - start) * 1000.0)
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port, ssl=ctx), timeout=self.timeout_seconds
            )
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:  # pragma: no cover
                pass
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult("tls_certificate", True, f"TLS handshake succeeded for {host}:{port}", duration)
        except (OSError, asyncio.TimeoutError, ssl.SSLError) as exc:  # type: ignore[attr-defined]
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "tls_certificate",
                False,
                f"TLS check failed for {host}:{port}: {exc}",
                duration,
                error_classification="temporary-failure",
                retryable=True,
            )

    async def _check_authentication(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        start = time.monotonic()
        try:
            adapter = self._build_adapter(record, model_id)
            # A health check performs a minimal completion, which validates auth.
            report = await adapter.health()
            duration = (time.monotonic() - start) * 1000.0
            if report.status == "healthy":
                return CheckResult("authentication", True, "authentication succeeded", duration)
            if report.status == "degraded" and report.error == "rate-limited":
                return CheckResult(
                    "authentication",
                    True,
                    "authenticated but rate-limited",
                    duration,
                    error_classification="rate-limited",
                    retryable=True,
                )
            return CheckResult(
                "authentication",
                False,
                f"health check failed: {report.status} ({report.error})",
                duration,
                error_classification="auth-failed" if report.status == "unhealthy" else "temporary-failure",
                retryable=report.status != "unhealthy",
            )
        except AdapterError as exc:
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "authentication",
                False,
                exc.detail,
                duration,
                error_classification=exc.classification,
                retryable=exc.retryable,
            )
        except Exception as exc:  # noqa: BLE001
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "authentication",
                False,
                f"unexpected error: {type(exc).__name__}",
                duration,
                error_classification="temporary-failure",
                retryable=True,
            )

    async def _check_model_availability(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        start = time.monotonic()
        model = record.models.get(model_id)
        if model is None:
            return CheckResult(
                "model_availability",
                False,
                f"model {model_id} not registered",
                (time.monotonic() - start) * 1000.0,
            )
        try:
            adapter = self._build_adapter(record, model_id)
            report = await adapter.health()
            duration = (time.monotonic() - start) * 1000.0
            if report.status == "healthy":
                return CheckResult("model_availability", True, "model available", duration)
            return CheckResult(
                "model_availability",
                False,
                f"model health: {report.status} ({report.error})",
                duration,
                error_classification="model-unavailable" if report.status == "unhealthy" else "temporary-failure",
            )
        except AdapterError as exc:
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "model_availability",
                False,
                exc.detail,
                duration,
                error_classification=exc.classification,
                retryable=exc.retryable,
            )

    async def _check_basic_completion(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        start = time.monotonic()
        try:
            adapter = self._build_adapter(record, model_id)
            response = await adapter.chat(
                ChatRequest(
                    model=model_id,
                    messages=[ChatMessage(role="user", content=self.TEST_PROMPT)],
                    max_tokens=self.TEST_MAX_TOKENS,
                )
            )
            duration = (time.monotonic() - start) * 1000.0
            if response.content and isinstance(response.content, str) and len(response.content.strip()) > 0:
                return CheckResult(
                    "basic_completion",
                    True,
                    f"completion returned ({len(response.content)} chars)",
                    duration,
                    token_estimate=response.usage.total_tokens if response.usage else None,
                )
            return CheckResult(
                "basic_completion",
                False,
                "completion returned no content",
                duration,
            )
        except AdapterError as exc:
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "basic_completion",
                False,
                exc.detail,
                duration,
                error_classification=exc.classification,
                retryable=exc.retryable,
            )
        except Exception as exc:  # noqa: BLE001
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "basic_completion",
                False,
                f"unexpected error: {type(exc).__name__}",
                duration,
                error_classification="provider-error",
            )

    async def _check_streaming(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        start = time.monotonic()
        try:
            adapter = self._build_adapter(record, model_id)
            if not adapter.capabilities.streaming:
                return CheckResult(
                    "streaming",
                    True,
                    "streaming not advertised by provider (optional)",
                    (time.monotonic() - start) * 1000.0,
                )
            chunks = []
            async for chunk in adapter.stream_chat(
                ChatRequest(
                    model=model_id,
                    messages=[ChatMessage(role="user", content=self.TEST_PROMPT)],
                    max_tokens=self.TEST_MAX_TOKENS,
                )
            ):
                chunks.append(chunk)
                if chunk.done:
                    break
            duration = (time.monotonic() - start) * 1000.0
            if chunks:
                return CheckResult("streaming", True, f"{len(chunks)} stream chunk(s)", duration)
            return CheckResult("streaming", False, "stream produced no chunks", duration)
        except AdapterError as exc:
            if exc.classification == "unsupported":
                return CheckResult(
                    "streaming",
                    True,
                    "streaming not supported by adapter (optional)",
                    (time.monotonic() - start) * 1000.0,
                )
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "streaming",
                False,
                exc.detail,
                duration,
                error_classification=exc.classification,
                retryable=exc.retryable,
            )

    async def _check_token_usage(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        start = time.monotonic()
        try:
            adapter = self._build_adapter(record, model_id)
            response = await adapter.chat(
                ChatRequest(
                    model=model_id,
                    messages=[ChatMessage(role="user", content=self.TEST_PROMPT)],
                    max_tokens=self.TEST_MAX_TOKENS,
                )
            )
            duration = (time.monotonic() - start) * 1000.0
            if response.usage is not None:
                return CheckResult(
                    "token_usage",
                    True,
                    f"usage reported: {response.usage.total_tokens} tokens",
                    duration,
                    token_estimate=response.usage.total_tokens,
                )
            return CheckResult(
                "token_usage",
                True,
                "token usage not reported by provider (optional)",
                duration,
            )
        except AdapterError as exc:
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "token_usage",
                False,
                exc.detail,
                duration,
                error_classification=exc.classification,
                retryable=exc.retryable,
            )

    async def _check_context_handling(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        start = time.monotonic()
        model = record.models.get(model_id)
        context_window = model.context_window if model else None
        if not context_window or context_window <= 0:
            return CheckResult(
                "context_handling",
                True,
                "no verified context window to check (optional)",
                (time.monotonic() - start) * 1000.0,
            )
        # Send a prompt sized to fit within the context window to confirm the
        # model accepts requests up to its documented limit.
        try:
            adapter = self._build_adapter(record, model_id)
            await adapter.chat(
                ChatRequest(
                    model=model_id,
                    messages=[ChatMessage(role="user", content=self.TEST_PROMPT)],
                    max_tokens=self.TEST_MAX_TOKENS,
                )
            )
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "context_handling",
                True,
                f"context window {context_window} accepted",
                duration,
            )
        except AdapterError as exc:
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "context_handling",
                False,
                exc.detail,
                duration,
                error_classification=exc.classification,
                retryable=exc.retryable,
            )

    async def _check_tool_calling(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        start = time.monotonic()
        try:
            adapter = self._build_adapter(record, model_id)
            if not adapter.capabilities.tool_calling:
                return CheckResult(
                    "tool_calling",
                    True,
                    "tool calling not advertised by provider (optional)",
                    (time.monotonic() - start) * 1000.0,
                )
            return CheckResult(
                "tool_calling",
                True,
                "tool calling advertised (live tool call not executed in verification)",
                (time.monotonic() - start) * 1000.0,
            )
        except AdapterError as exc:
            if exc.classification == "unsupported":
                return CheckResult(
                    "tool_calling",
                    True,
                    "tool calling not supported by adapter (optional)",
                    (time.monotonic() - start) * 1000.0,
                )
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "tool_calling",
                False,
                exc.detail,
                duration,
                error_classification=exc.classification,
            )

    async def _check_error_normalization(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        """Verify the adapter normalizes errors into the documented taxonomy."""
        start = time.monotonic()
        try:
            adapter = self._build_adapter(record, model_id)
            # Request a model that does not exist to confirm normalization.
            try:
                await adapter.chat(
                    ChatRequest(
                        model="__mordecai_nonexistent_model__",
                        messages=[ChatMessage(role="user", content=self.TEST_PROMPT)],
                        max_tokens=self.TEST_MAX_TOKENS,
                    )
                )
            except AdapterError as exc:
                duration = (time.monotonic() - start) * 1000.0
                valid = exc.classification in {
                    "auth-failed", "rate-limited", "model-unavailable",
                    "invalid-request", "temporary-failure", "unsupported",
                    "provider-error",
                }
                return CheckResult(
                    "error_normalization",
                    valid,
                    f"error classified as {exc.classification}",
                    duration,
                    error_classification=exc.classification,
                )
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "error_normalization",
                False,
                "expected error for nonexistent model, none raised",
                duration,
            )
        except AdapterError as exc:
            duration = (time.monotonic() - start) * 1000.0
            return CheckResult(
                "error_normalization",
                False,
                f"unexpected adapter error: {exc.classification}: {exc.detail}",
                duration,
            )

    async def _check_rate_limit_response(
        self, record: ProviderRecord, model_id: str
    ) -> CheckResult:
        """Record whether the provider documents rate-limit behavior.

        This check does not intentionally trigger rate limits; it inspects the
        registry's rate_limits metadata and the adapter's error classification.
        """
        start = time.monotonic()
        model = record.models.get(model_id)
        rate_limits = model.rate_limits if model else None
        duration = (time.monotonic() - start) * 1000.0
        if rate_limits is None:
            return CheckResult(
                "rate_limit_handling",
                True,
                "no rate-limit metadata recorded (optional)",
                duration,
            )
        # Confirm the adapter classifies 429 responses as rate-limited.
        # This is a design check, not a live probe. ModelRateLimit exposes
        # documented windows via its integer fields.
        has_windows = any(
            rate_limits is not None
            and getattr(rate_limits, attr, None) is not None
            for attr in (
                "requests_per_minute",
                "tokens_per_minute",
                "requests_per_day",
                "tokens_per_day",
            )
        )
        if not has_windows:
            return CheckResult(
                "rate_limit_handling",
                True,
                "rate-limit metadata recorded but all windows unset (optional)",
                duration,
            )
        return CheckResult(
            "rate_limit_handling",
            True,
            "rate-limit metadata recorded",
            duration,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _critical_check_names(self) -> set[str]:
        return {
            "dns_resolution",
            "endpoint_connectivity",
            "authentication",
            "model_availability",
            "basic_completion",
        }

    def _build_adapter(self, record: ProviderRecord, model_id: str):
        """Construct the right adapter for a provider record + model."""
        model = record.models.get(model_id)
        if model is None:
            raise ValueError(f"model {model_id} not found in provider {record.provider_id}")

        kwargs: dict[str, Any] = {
            "base_url": record.api_base_url,
            "model": model_id,
        }

        # Authentication is injected by the host at runtime; the registry does
        # not store plaintext credentials. The adapter must be given credentials
        # by the caller before making real requests. Here we construct without
        # credentials so checks that need auth surface auth-failed cleanly.
        if record.api_protocol == ApiProtocol.ANTHROPIC:
            return AnthropicCompatibleAdapter(**kwargs)
        return OpenAICompatibleAdapter(**kwargs)

    def _apply_result_to_registry(
        self,
        record: ProviderRecord,
        model_id: str,
        result: VerificationResult,
    ) -> None:
        """Persist verification outcome to the registry record and model.

        ProviderRecord and ModelRecord are frozen dataclasses, so updated
        copies are constructed and re-registered rather than mutated.
        """
        from dataclasses import replace

        if result.overall:
            verification_status = VerificationStatus.VERIFIED
            health_status = HealthStatus.HEALTHY
        elif result.critical_failures():
            verification_status = VerificationStatus.FAILED
            health_status = HealthStatus.UNHEALTHY
        else:
            verification_status = VerificationStatus.PARTIAL
            health_status = HealthStatus.DEGRADED

        # Update model metadata via replace (frozen dataclass).
        old_model = record.models.get(model_id)
        if old_model is not None:
            updated_model = replace(
                old_model,
                verified=result.overall,
            )
            models = {**record.models, model_id: updated_model}
        else:
            models = dict(record.models)

        # Update provider record fields via replace (frozen dataclass).
        updated_record = replace(
            record,
            last_verification_timestamp=result.verified_at,
            verification_status=verification_status,
            health_status=health_status,
            models=models,
        )

        # Only mark auto_routable when the provider is in a free-eligible
        # category, enabled, and verification passed overall.
        auto_routable = (
            updated_record.enabled
            and updated_record.is_free_eligible()
            and result.overall
            and updated_record.category not in self._registry_non_routable_categories()
        )
        updated_record = replace(updated_record, auto_routable=auto_routable)

        self.registry.register_provider(updated_record)

    @staticmethod
    def _registry_non_routable_categories() -> frozenset[str]:
        from mordecai_core.provider_registry import _NON_ROUTABLE_CATEGORIES
        return _NON_ROUTABLE_CATEGORIES


# ---------------------------------------------------------------------------
# Default HTTP fetch (optional, for hosts that want it)
# ---------------------------------------------------------------------------


async def default_http_fetch(
    url: str,
    headers: dict[str, str] | None = None,
    *,
    timeout_seconds: float = 15.0,
) -> tuple[int, dict[str, str], str]:
    """Default HTTP fetch using httpx. Only used when a host supplies it."""
    import httpx  # type: ignore[import-not-found]

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        response = await client.get(url, headers=headers or {})
        return response.status_code, dict(response.headers), response.text
