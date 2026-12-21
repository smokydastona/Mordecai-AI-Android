"""Persistent quota and rate-limit manager for Mordecai Provider Intelligence.

Tracks provider usage (requests, tokens, daily/monthly consumption, remaining
quota, reset times, rate-limit windows, error rates, and last success/failure)
and drives free-provider failover decisions.

Design principles:
* Never invent remaining quota when a provider does not expose it.
* Use clearly labelled estimates when exact usage is unavailable.
* Rate-limit responses honour Retry-After headers.
* Never fall back to a paid service.
* Never rotate accounts or credentials to evade provider limits.
* Bounded retries with backoff; cancellation respected.
"""

from __future__ import annotations

import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class QuotaSnapshot:
    """Point-in-time quota information for one provider/model."""

    provider_id: str
    model_id: str
    requests_made: int
    tokens_consumed: int
    daily_usage: int
    monthly_usage: int
    daily_limit: int | None
    monthly_limit: int | None
    remaining_quota: int | None
    remaining_is_estimate: bool
    reset_time: str | None
    rate_limit_windows: dict[str, int]  # window label -> requests in window
    error_rate: float  # 0.0-1.0
    last_success: str | None
    last_failure: str | None
    last_failure_classification: str | None
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class FailoverDecision:
    """Result of a failover evaluation."""

    should_failover: bool
    reason: str
    retry_appropriate: bool
    retry_after_seconds: float | None
    alternative_provider: str | None
    alternative_model: str | None
    paid_fallback: bool = False  # always False unless caller explicitly allows

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Quota tracker
# ---------------------------------------------------------------------------


class QuotaTracker:
    """Tracks per-provider/model usage in memory, persisted externally."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._usage: dict[str, dict[str, Any]] = {}

    def _key(self, provider_id: str, model_id: str) -> str:
        return f"{provider_id}:{model_id}"

    def _now(self) -> str:
        return datetime.now(UTC).isoformat()

    def record_request(
        self,
        provider_id: str,
        model_id: str,
        *,
        tokens: int = 0,
        success: bool = True,
        error_classification: str | None = None,
    ) -> None:
        """Record a completed request and its outcome."""
        key = self._key(provider_id, model_id)
        now = datetime.now(UTC)
        today = now.strftime("%Y-%m-%d")
        month = now.strftime("%Y-%m")

        with self._lock:
            entry = self._usage.setdefault(
                key,
                {
                    "requests_made": 0,
                    "tokens_consumed": 0,
                    "daily_usage": 0,
                    "daily_date": today,
                    "monthly_usage": 0,
                    "monthly_month": month,
                    "error_count": 0,
                    "last_success": None,
                    "last_failure": None,
                    "last_failure_classification": None,
                    "updated_at": self._now(),
                },
            )

            # Reset daily/monthly counters if the period changed.
            if entry.get("daily_date") != today:
                entry["daily_usage"] = 0
                entry["daily_date"] = today
            if entry.get("monthly_month") != month:
                entry["monthly_usage"] = 0
                entry["monthly_month"] = month

            entry["requests_made"] += 1
            entry["tokens_consumed"] += tokens
            entry["daily_usage"] += 1
            entry["monthly_usage"] += 1
            entry["updated_at"] = self._now()

            if success:
                entry["last_success"] = self._now()
            else:
                entry["error_count"] += 1
                entry["last_failure"] = self._now()
                entry["last_failure_classification"] = error_classification

    def record_tokens(
        self,
        provider_id: str,
        model_id: str,
        tokens: int,
    ) -> None:
        """Record additional token consumption (e.g. from usage headers)."""
        key = self._key(provider_id, model_id)
        with self._lock:
            entry = self._usage.setdefault(
                key,
                {
                    "requests_made": 0,
                    "tokens_consumed": 0,
                    "daily_usage": 0,
                    "daily_date": datetime.now(UTC).strftime("%Y-%m-%d"),
                    "monthly_usage": 0,
                    "monthly_month": datetime.now(UTC).strftime("%Y-%m"),
                    "error_count": 0,
                    "last_success": None,
                    "last_failure": None,
                    "last_failure_classification": None,
                    "updated_at": self._now(),
                },
            )
            entry["tokens_consumed"] += tokens
            entry["updated_at"] = self._now()

    def snapshot(
        self,
        provider_id: str,
        model_id: str,
        *,
        daily_limit: int | None = None,
        monthly_limit: int | None = None,
        remaining_quota: int | None = None,
        remaining_is_estimate: bool = True,
        reset_time: str | None = None,
        rate_limit_windows: dict[str, int] | None = None,
    ) -> QuotaSnapshot:
        """Build a QuotaSnapshot from tracked usage plus provider-reported limits."""
        key = self._key(provider_id, model_id)
        with self._lock:
            entry = self._usage.get(key, {})
            total_requests = entry.get("requests_made", 0)
            total_errors = entry.get("error_count", 0)
            error_rate = total_errors / total_requests if total_requests > 0 else 0.0

        return QuotaSnapshot(
            provider_id=provider_id,
            model_id=model_id,
            requests_made=int(entry.get("requests_made", 0)),
            tokens_consumed=int(entry.get("tokens_consumed", 0)),
            daily_usage=int(entry.get("daily_usage", 0)),
            monthly_usage=int(entry.get("monthly_usage", 0)),
            daily_limit=daily_limit,
            monthly_limit=monthly_limit,
            remaining_quota=remaining_quota,
            remaining_is_estimate=remaining_is_estimate,
            reset_time=reset_time,
            rate_limit_windows=rate_limit_windows or {},
            error_rate=error_rate,
            last_success=entry.get("last_success"),
            last_failure=entry.get("last_failure"),
            last_failure_classification=entry.get("last_failure_classification"),
            updated_at=self._now(),
        )

    def all_snapshots(self) -> dict[str, QuotaSnapshot]:
        """Return snapshots for all tracked providers (without external limits)."""
        result: dict[str, QuotaSnapshot] = {}
        with self._lock:
            for key in self._usage:
                provider_id, model_id = key.split(":", 1)
                result[key] = self.snapshot(provider_id, model_id)
        return result


# ---------------------------------------------------------------------------
# Quota manager
# ---------------------------------------------------------------------------


class QuotaManager:
    """Manages quota state and limits for providers, combining tracked usage
    with provider-reported limits."""

    def __init__(self, tracker: QuotaTracker | None = None) -> None:
        self.tracker = tracker or QuotaTracker()
        # Provider-reported limits: (provider_id, model_id) -> limits dict
        self._limits: dict[str, dict[str, Any]] = {}
        self._lock = threading.RLock()

    def set_limits(
        self,
        provider_id: str,
        model_id: str,
        *,
        daily_limit: int | None = None,
        monthly_limit: int | None = None,
        remaining_quota: int | None = None,
        remaining_is_estimate: bool = True,
        reset_time: str | None = None,
        rate_limit_windows: dict[str, int] | None = None,
    ) -> None:
        """Record provider-reported limits. Never invents values; unset fields
        remain None and are labelled as estimates."""
        key = f"{provider_id}:{model_id}"
        with self._lock:
            self._limits[key] = {
                "daily_limit": daily_limit,
                "monthly_limit": monthly_limit,
                "remaining_quota": remaining_quota,
                "remaining_is_estimate": remaining_is_estimate,
                "reset_time": reset_time,
                "rate_limit_windows": rate_limit_windows or {},
            }

    def snapshot(
        self,
        provider_id: str,
        model_id: str,
    ) -> QuotaSnapshot:
        key = f"{provider_id}:{model_id}"
        with self._lock:
            limits = self._limits.get(key, {})
        return self.tracker.snapshot(
            provider_id,
            model_id,
            daily_limit=limits.get("daily_limit"),
            monthly_limit=limits.get("monthly_limit"),
            remaining_quota=limits.get("remaining_quota"),
            remaining_is_estimate=limits.get("remaining_is_estimate", True),
            reset_time=limits.get("reset_time"),
            rate_limit_windows=limits.get("rate_limit_windows"),
        )

    def record_request(
        self,
        provider_id: str,
        model_id: str,
        *,
        tokens: int = 0,
        success: bool = True,
        error_classification: str | None = None,
    ) -> None:
        self.tracker.record_request(
            provider_id, model_id, tokens=tokens, success=success,
            error_classification=error_classification,
        )

    def is_quota_exhausted(self, provider_id: str, model_id: str) -> bool:
        """Return True if remaining quota is known to be 0 or below.

        Returns False (not exhausted) when quota is unknown -- never assume
        exhaustion from missing data.
        """
        snap = self.snapshot(provider_id, model_id)
        if snap.remaining_quota is None:
            return False
        return snap.remaining_quota <= 0

    def is_rate_limited(
        self,
        provider_id: str,
        model_id: str,
        *,
        retry_after_header: str | None = None,
    ) -> tuple[bool, float | None]:
        """Check whether the provider is currently rate-limited.

        Returns (is_rate_limited, retry_after_seconds).
        """
        snap = self.snapshot(provider_id, model_id)
        if retry_after_header is not None:
            try:
                return True, float(retry_after_header)
            except ValueError:
                return True, None
        # Check rate-limit windows for recent breaches.
        windows = snap.rate_limit_windows or {}
        for window_label, count in windows.items():
            if count > 0:
                # A nonzero count in a tracked window suggests active limiting.
                return True, None
        return False, None


# ---------------------------------------------------------------------------
# Failover manager
# ---------------------------------------------------------------------------


class FailoverManager:
    """Decides whether and how to fail over when a provider fails."""

    # Error classifications that should NOT be retried.
    NON_RETRYABLE = frozenset({
        "auth-failed", "invalid-request", "model-unavailable", "unsupported",
    })

    # Classifications that ARE retryable with backoff.
    RETRYABLE = frozenset({
        "temporary-failure", "rate-limited", "provider-error",
    })

    def __init__(
        self,
        quota_manager: QuotaManager | None = None,
        *,
        max_retries: int = 3,
        base_backoff_seconds: float = 1.0,
    ) -> None:
        self.quota_manager = quota_manager or QuotaManager()
        self.max_retries = max_retries
        self.base_backoff_seconds = base_backoff_seconds
        self._retry_counts: dict[str, int] = {}
        self._lock = threading.RLock()

    def evaluate_failure(
        self,
        provider_id: str,
        model_id: str,
        classification: str,
        *,
        retry_after_header: str | None = None,
        attempt: int = 1,
        allow_paid: bool = False,
    ) -> FailoverDecision:
        """Evaluate a provider failure and return a failover decision.

        Never recommends a paid fallback unless allow_paid is explicitly True.
        Never rotates credentials to evade limits.
        """
        key = f"{provider_id}:{model_id}"
        retry_after: float | None = None

        # Honor Retry-After header for rate-limited and temporary failures.
        if classification in ("rate-limited", "temporary-failure") and retry_after_header is not None:
            try:
                retry_after = float(retry_after_header)
            except ValueError:
                retry_after = None

        # Determine retry appropriateness.
        if classification in self.NON_RETRYABLE:
            retry_appropriate = False
            reason = f"{classification}: not retryable; fail over to alternative"
        elif classification in self.RETRYABLE:
            with self._lock:
                count = self._retry_counts.get(key, 0)
                if count >= self.max_retries:
                    retry_appropriate = False
                    reason = (
                        f"{classification}: max retries ({self.max_retries}) "
                        "exceeded; fail over to alternative"
                    )
                else:
                    retry_appropriate = True
                    backoff = self.base_backoff_seconds * (2 ** (count))
                    if retry_after is not None:
                        backoff = max(backoff, retry_after)
                    reason = (
                        f"{classification}: retryable, attempt {attempt}, "
                        f"backoff {backoff:.1f}s"
                    )
                    self._retry_counts[key] = count + 1
        else:
            retry_appropriate = False
            reason = f"{classification}: unknown classification; fail over to alternative"

        # Quota exhaustion check.
        quota_exhausted = self.quota_manager.is_quota_exhausted(provider_id, model_id)
        if quota_exhausted:
            retry_appropriate = False
            reason = "quota exhausted; fail over to alternative free provider"

        # Identify alternative (handled by caller/router; we just indicate).
        return FailoverDecision(
            should_failover=not retry_appropriate,
            reason=reason,
            retry_appropriate=retry_appropriate,
            retry_after_seconds=retry_after,
            alternative_provider=None,  # set by router based on eligible candidates
            alternative_model=None,
            paid_fallback=False,
        )

    def record_success(self, provider_id: str, model_id: str) -> None:
        """Reset retry count on a successful request."""
        key = f"{provider_id}:{model_id}"
        with self._lock:
            self._retry_counts.pop(key, None)

    def reset_retries(self, provider_id: str, model_id: str) -> None:
        key = f"{provider_id}:{model_id}"
        with self._lock:
            self._retry_counts.pop(key, None)

    def should_retry(
        self,
        provider_id: str,
        model_id: str,
        classification: str,
        *,
        retry_after_header: str | None = None,
        attempt: int = 1,
    ) -> tuple[bool, float | None]:
        """Convenience: should we retry this request?"""
        decision = self.evaluate_failure(
            provider_id, model_id, classification,
            retry_after_header=retry_after_header, attempt=attempt,
        )
        return decision.retry_appropriate, decision.retry_after_seconds


# ---------------------------------------------------------------------------
# Convenience: combined failover-aware request helper
# ---------------------------------------------------------------------------


def classify_http_error(status_code: int) -> str:
    """Classify an HTTP status code into the standard error taxonomy."""
    if status_code in (401, 403):
        return "auth-failed"
    if status_code == 429:
        return "rate-limited"
    if status_code == 404:
        return "model-unavailable"
    if status_code in (400, 422):
        return "invalid-request"
    if status_code in (500, 502, 503, 504):
        return "temporary-failure"
    return "provider-error"


__all__ = [
    "QuotaSnapshot",
    "FailoverDecision",
    "QuotaTracker",
    "QuotaManager",
    "FailoverManager",
    "classify_http_error",
]
