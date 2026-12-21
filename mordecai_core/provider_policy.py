"""Centralized free-only policy gate for Mordecai Provider Intelligence.

Implements the strict free-only policy that determines whether a provider/model
combination is eligible for automatic routing. This gate is consulted before
every external inference request to ensure Mordecai never consumes paid inference
credits.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional, Tuple

from mordecai_core.provider_registry import (
    ProviderRecord,
    ProviderRegistry,
    VerificationStatus,
    _NON_ROUTABLE_CATEGORIES,
    _FREE_ELIGIBLE_CATEGORIES,
)


class RoutingEligibility(Enum):
    ELIGIBLE = "eligible"
    BLOCKED_FREE_ONLY = "blocked_free_only"  # should never be used in production
    BLOCKED_UNVERIFIED = "blocked_unverified"
    BLOCKED_CARD_REQUIRED = "blocked_card_required"
    BLOCKED_UNKNOWN = "blocked_unknown"


@dataclass(frozen=True)
class PolicyGate:
    """Centralized policy gate that evaluates provider eligibility for automatic routing."""
    registry: ProviderRegistry
    quota_manager: Any  # QuotaManager or compatible interface with snapshot()
    credentials: Dict[str, str]  # provider_id -> credentials
    settings: Any  # Settings object for routing preferences and billing flags

    def is_free_only_eligible(self, provider_record: ProviderRecord, model_id: str) -> Tuple[bool, RoutingEligibility]:
        """Evaluate if provider+model is eligible for automatic routing under free-only policy.

        Checks (all must pass):
        1. Provider is enabled
        2. Provider category is not card-required, trial/promotional, or paid
        3. Provider category is free-eligible
        4. Provider verification status is verified
        5. Free quota is available (via quota manager)
        6. No card requirement
        7. No unmet account requirements
        """
        # 1. Provider enabled
        if not provider_record.enabled:
            return False, RoutingEligibility.BLOCKED_UNVERIFIED

        # 2. Category must not be non-routable (card-required, trial/promotional, paid)
        if provider_record.category in _NON_ROUTABLE_CATEGORIES:
            return False, RoutingEligibility.BLOCKED_FREE_ONLY

        # 3. Category must be free-eligible
        if provider_record.category not in _FREE_ELIGIBLE_CATEGORIES:
            return False, RoutingEligibility.BLOCKED_FREE_ONLY

        # 4. Verification status must be verified
        if provider_record.verification_status != VerificationStatus.VERIFIED:
            return False, RoutingEligibility.BLOCKED_UNVERIFIED

        # 5. Free quota availability check
        snapshot = self.quota_manager.snapshot(provider_record.provider_id, model_id) if self.quota_manager else None
        if not self._has_remaining_quota(snapshot):
            return False, RoutingEligibility.BLOCKED_FREE_ONLY

        # 6. Card requirement check
        if provider_record.card_required:
            return False, RoutingEligibility.BLOCKED_CARD_REQUIRED

        # 7. Account requirement check
        if provider_record.account_required and not self._has_valid_account(provider_record):
            return False, RoutingEligibility.BLOCKED_FREE_ONLY

        return True, RoutingEligibility.ELIGIBLE

    def _has_remaining_quota(self, snapshot) -> bool:
        if snapshot is None:
            return False
        if snapshot.provider_id == "local-inference":
            return True
        if snapshot.remaining_quota is None or snapshot.remaining_quota <= 0:
            return False
        return True

    def _has_valid_account(self, provider_record: ProviderRecord) -> bool:
        if provider_record.account_required:
            return self.credentials.get(provider_record.provider_id) is not None
        return True

    def evaluate_request(self, provider_id: str, model_id: str) -> RoutingEligibility:
        """Quick check: get eligibility status without full provider record."""
        rec = self.registry.get_provider(provider_id)
        if not rec:
            return RoutingEligibility.BLOCKED_UNKNOWN
        ok, reason = self.is_free_only_eligible(rec, model_id)
        return RoutingEligibility.ELIGIBLE if ok else reason


def build_free_only_policy_gate(
    registry: ProviderRegistry,
    quota_manager: Any,
    credentials: Dict[str, str],
    settings: Any,
) -> PolicyGate:
    """Build a PolicyGate instance with the current system state."""
    return PolicyGate(
        registry=registry,
        quota_manager=quota_manager,
        credentials=credentials,
        settings=settings,
    )
