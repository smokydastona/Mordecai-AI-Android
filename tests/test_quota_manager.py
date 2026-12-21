"""Tests for mordecai_core.quota_manager.

Deterministic tests; no network or external provider.
"""

from __future__ import annotations

import pytest

from mordecai_core.quota_manager import (
    FailoverDecision,
    FailoverManager,
    QuotaManager,
    QuotaSnapshot,
    QuotaTracker,
    classify_http_error,
)


# ---------------------------------------------------------------------------
# QuotaTracker tests
# ---------------------------------------------------------------------------


def test_tracker_record_request_success():
    tracker = QuotaTracker()
    tracker.record_request("provider-a", "model-1", tokens=10, success=True)

    snap = tracker.snapshot("provider-a", "model-1")
    assert snap.requests_made == 1
    assert snap.tokens_consumed == 10
    assert snap.last_success is not None
    assert snap.last_failure is None
    assert snap.error_rate == 0.0


def test_tracker_record_request_failure():
    tracker = QuotaTracker()
    tracker.record_request("provider-a", "model-1", tokens=0, success=False,
                           error_classification="auth-failed")

    snap = tracker.snapshot("provider-a", "model-1")
    assert snap.requests_made == 1
    assert snap.last_failure is not None
    assert snap.last_failure_classification == "auth-failed"
    assert snap.error_rate == 1.0


def test_tracker_multiple_requests_error_rate():
    tracker = QuotaTracker()
    tracker.record_request("p", "m", tokens=5, success=True)
    tracker.record_request("p", "m", tokens=5, success=True)
    tracker.record_request("p", "m", tokens=5, success=False,
                           error_classification="rate-limited")

    snap = tracker.snapshot("p", "m")
    assert snap.requests_made == 3
    assert snap.tokens_consumed == 15
    assert snap.error_rate == 1 / 3


def test_tracker_daily_reset():
    tracker = QuotaTracker()
    tracker.record_request("p", "m", tokens=1, success=True)
    entry = tracker._usage["p:m"]
    entry["daily_date"] = "2020-01-01"  # force a different day
    tracker.record_request("p", "m", tokens=1, success=True)

    snap = tracker.snapshot("p", "m")
    assert snap.daily_usage == 1  # reset because date changed
    assert snap.requests_made == 2  # total still accumulates


def test_tracker_snapshot_unknown_provider():
    tracker = QuotaTracker()
    snap = tracker.snapshot("nonexistent", "model")
    assert snap.requests_made == 0
    assert snap.error_rate == 0.0


# ---------------------------------------------------------------------------
# QuotaManager tests
# ---------------------------------------------------------------------------


def test_manager_set_limits_and_snapshot():
    manager = QuotaManager()
    manager.set_limits("p", "m", daily_limit=100, monthly_limit=3000,
                       remaining_quota=50, remaining_is_estimate=False,
                       reset_time="2024-02-01T00:00:00+00:00",
                       rate_limit_windows={"minute": 10})

    manager.record_request("p", "m", tokens=20, success=True)

    snap = manager.snapshot("p", "m")
    assert snap.daily_limit == 100
    assert snap.monthly_limit == 3000
    assert snap.remaining_quota == 50
    assert snap.remaining_is_estimate is False
    assert snap.reset_time == "2024-02-01T00:00:00+00:00"
    assert snap.rate_limit_windows == {"minute": 10}
    assert snap.requests_made == 1
    assert snap.tokens_consumed == 20


def test_manager_is_quota_exhausted_unknown_is_false():
    manager = QuotaManager()
    assert manager.is_quota_exhausted("p", "m") is False


def test_manager_is_quota_exhausted_zero():
    manager = QuotaManager()
    manager.set_limits("p", "m", remaining_quota=0)
    assert manager.is_quota_exhausted("p", "m") is True


def test_manager_is_quota_exhausted_positive():
    manager = QuotaManager()
    manager.set_limits("p", "m", remaining_quota=100)
    assert manager.is_quota_exhausted("p", "m") is False


def test_manager_never_invents_quota():
    """When no limits are set, remaining_quota must be None, not a guess."""
    manager = QuotaManager()
    snap = manager.snapshot("p", "m")
    assert snap.remaining_quota is None
    assert snap.remaining_is_estimate is True


# ---------------------------------------------------------------------------
# FailoverManager tests
# ---------------------------------------------------------------------------


def test_failover_auth_failed_not_retryable():
    fm = FailoverManager()
    decision = fm.evaluate_failure("p", "m", "auth-failed")

    assert decision.should_failover is True
    assert decision.retry_appropriate is False
    assert decision.paid_fallback is False
    assert "not retryable" in decision.reason


def test_failover_model_unavailable_not_retryable():
    fm = FailoverManager()
    decision = fm.evaluate_failure("p", "m", "model-unavailable")

    assert decision.should_failover is True
    assert decision.retry_appropriate is False


def test_failover_rate_limited_retryable():
    fm = FailoverManager()
    decision = fm.evaluate_failure("p", "m", "rate-limited",
                                   retry_after_header="30", attempt=1)

    assert decision.retry_appropriate is True
    assert decision.retry_after_seconds == 30.0
    assert decision.should_failover is False


def test_failover_temporary_failure_retryable():
    fm = FailoverManager()
    decision = fm.evaluate_failure("p", "m", "temporary-failure", attempt=1)

    assert decision.retry_appropriate is True
    assert decision.should_failover is False
    assert "backoff" in decision.reason


def test_failover_temporary_failure_with_retry_after():
    fm = FailoverManager()
    decision = fm.evaluate_failure("p", "m", "temporary-failure",
                                   retry_after_header="60", attempt=1)

    assert decision.retry_appropriate is True
    assert decision.retry_after_seconds == 60.0


def test_failover_max_retries_exceeded():
    fm = FailoverManager(max_retries=2)
    # First two attempts retryable
    d1 = fm.evaluate_failure("p", "m", "temporary-failure", attempt=1)
    d2 = fm.evaluate_failure("p", "m", "temporary-failure", attempt=2)
    assert d1.retry_appropriate is True
    assert d2.retry_appropriate is True
    # Third attempt exceeds max retries
    d3 = fm.evaluate_failure("p", "m", "temporary-failure", attempt=3)
    assert d3.retry_appropriate is False
    assert d3.should_failover is True


def test_failover_record_success_resets_retries():
    fm = FailoverManager(max_retries=1)
    fm.evaluate_failure("p", "m", "temporary-failure", attempt=1)
    fm.record_success("p", "m")
    # After success, retry count reset; should retry again.
    d = fm.evaluate_failure("p", "m", "temporary-failure", attempt=1)
    assert d.retry_appropriate is True


def test_failover_quota_exhausted_not_retryable():
    qm = QuotaManager()
    qm.set_limits("p", "m", remaining_quota=0)
    fm = FailoverManager(quota_manager=qm)
    decision = fm.evaluate_failure("p", "m", "temporary-failure", attempt=1)

    assert decision.should_failover is True
    assert decision.retry_appropriate is False
    assert "quota exhausted" in decision.reason


def test_failover_never_paid_fallback_by_default():
    fm = FailoverManager()
    decision = fm.evaluate_failure("p", "m", "auth-failed")
    assert decision.paid_fallback is False


def test_classify_http_error():
    assert classify_http_error(401) == "auth-failed"
    assert classify_http_error(403) == "auth-failed"
    assert classify_http_error(429) == "rate-limited"
    assert classify_http_error(404) == "model-unavailable"
    assert classify_http_error(400) == "invalid-request"
    assert classify_http_error(422) == "invalid-request"
    assert classify_http_error(500) == "temporary-failure"
    assert classify_http_error(503) == "temporary-failure"
    assert classify_http_error(999) == "provider-error"


def test_failover_decision_to_dict():
    decision = FailoverDecision(
        should_failover=True,
        reason="auth failed",
        retry_appropriate=False,
        retry_after_seconds=None,
        alternative_provider=None,
        alternative_model=None,
        paid_fallback=False,
    )
    d = decision.to_dict()
    assert d["should_failover"] is True
    assert d["paid_fallback"] is False


def test_quota_snapshot_to_dict():
    snap = QuotaSnapshot(
        provider_id="p", model_id="m", requests_made=5, tokens_consumed=100,
        daily_usage=5, monthly_usage=5, daily_limit=100, monthly_limit=3000,
        remaining_quota=95, remaining_is_estimate=True, reset_time=None,
        rate_limit_windows={}, error_rate=0.0, last_success=None,
        last_failure=None, last_failure_classification=None, updated_at="t",
    )
    d = snap.to_dict()
    assert d["provider_id"] == "p"
    assert d["remaining_quota"] == 95
    assert d["remaining_is_estimate"] is True
