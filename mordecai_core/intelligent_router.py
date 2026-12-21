"""Task-aware intelligent model router for Mordecai Provider Intelligence.

Builds on the existing ``ModelRouter`` (engineering/orchestration/routing.py)
and integrates the provider registry, verification engine, and coding benchmarks
to select models based on actual capabilities, reliability, quota, privacy, and
user preferences.

Never selects a paid provider automatically. Free-tier eligibility is a hard
requirement for automatic routing. Paid/card-required/trial providers are
excluded unless the caller explicitly opts in.

Design principles:
* Routing decisions are explainable: every choice records why it was made.
* Task categories map to capability requirements; complexity adjusts context
  windows but never overrides hard capability filters.
* Local-only mode blocks all external routing.
* Privacy restrictions can block specific providers or categories.
* The router never invents quota or health data -- it uses what the registry
  and verification engine report, labelled as estimates when exact values are
  unavailable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from mordecai_core.provider_registry import (
    ApiProtocol,
    HealthStatus,
    ModelRateLimit,
    ModelRecord,
    ProviderCategory,
    ProviderRecord,
    ProviderRegistry,
    VerificationStatus,
)
from mordecai_core.provider_verification import VerificationEngine
from mordecai_core.coding_benchmarks import CodingBenchmarkSuite


# ---------------------------------------------------------------------------
# Task categories
# ---------------------------------------------------------------------------


class TaskCategory:
    GENERAL_CONVERSATION = "general_conversation"
    CODING = "coding"
    REPOSITORY_EXPLORATION = "repository_exploration"
    CODE_GENERATION = "code_generation"
    DEBUGGING = "debugging"
    CODE_REVIEW = "code_review"
    ARCHITECTURE_PLANNING = "architecture_planning"
    REASONING = "reasoning"
    DOCUMENTATION = "documentation"
    SUMMARIZATION = "summarization"
    EMBEDDINGS = "embeddings"
    VISION = "vision"
    LIGHTWEIGHT_BACKGROUND = "lightweight_background_tasks"


ALL_TASK_CATEGORIES: frozenset[str] = frozenset({
    TaskCategory.GENERAL_CONVERSATION,
    TaskCategory.CODING,
    TaskCategory.REPOSITORY_EXPLORATION,
    TaskCategory.CODE_GENERATION,
    TaskCategory.DEBUGGING,
    TaskCategory.CODE_REVIEW,
    TaskCategory.ARCHITECTURE_PLANNING,
    TaskCategory.REASONING,
    TaskCategory.DOCUMENTATION,
    TaskCategory.SUMMARIZATION,
    TaskCategory.EMBEDDINGS,
    TaskCategory.VISION,
    TaskCategory.LIGHTWEIGHT_BACKGROUND,
})


# Default capability requirements per task category. These are starting points;
# the caller can override any requirement per-request.
TASK_DEFAULTS: dict[str, dict[str, Any]] = {
    TaskCategory.GENERAL_CONVERSATION: {
        "min_context_window": 4096,
        "prefer_local": False,
    },
    TaskCategory.CODING: {
        "min_context_window": 8192,
        "prefer_local": False,
    },
    TaskCategory.REPOSITORY_EXPLORATION: {
        "min_context_window": 16384,
        "prefer_local": True,
    },
    TaskCategory.CODE_GENERATION: {
        "min_context_window": 8192,
        "prefer_local": False,
    },
    TaskCategory.DEBUGGING: {
        "min_context_window": 8192,
        "prefer_local": False,
    },
    TaskCategory.CODE_REVIEW: {
        "min_context_window": 16384,
        "prefer_local": False,
    },
    TaskCategory.ARCHITECTURE_PLANNING: {
        "min_context_window": 32768,
        "prefer_local": False,
    },
    TaskCategory.REASONING: {
        "min_context_window": 16384,
        "prefer_local": False,
    },
    TaskCategory.DOCUMENTATION: {
        "min_context_window": 8192,
        "prefer_local": False,
    },
    TaskCategory.SUMMARIZATION: {
        "min_context_window": 8192,
        "prefer_local": False,
    },
    TaskCategory.EMBEDDINGS: {
        "min_context_window": 4096,
        "prefer_local": True,
    },
    TaskCategory.VISION: {
        "min_context_window": 8192,
        "prefer_local": False,
    },
    TaskCategory.LIGHTWEIGHT_BACKGROUND: {
        "min_context_window": 2048,
        "prefer_local": True,
    },
}


# ---------------------------------------------------------------------------
# Routing inputs and outputs
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RoutingRequest:
    """A routing request describing what the caller needs."""

    task_category: str = TaskCategory.GENERAL_CONVERSATION
    min_context_window: int = 0
    prefer_local: bool = False
    local_only: bool = False
    privacy_restrict: bool = False  # prefer local/self-hosted over external
    preferred_provider: str | None = None
    preferred_model: str | None = None
    allow_paid: bool = False  # never True by default; must be explicit
    max_token_budget: int | None = None
    complexity: str = "medium"  # low | medium | high


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    """The result of a routing decision, with explanation."""

    provider_id: str
    model_id: str
    reason: str
    considered: list[dict[str, Any]] = field(default_factory=list)
    alternatives: list[dict[str, Any]] = field(default_factory=list)
    free_tier_eligible: bool = True
    local: bool = False
    paid: bool = False
    estimated_latency_ms: float | None = None
    task_category: str = TaskCategory.GENERAL_CONVERSATION


@dataclass(slots=True)
class ProviderCandidate:
    """A candidate provider/model pair with scoring metadata."""

    provider_id: str
    model_id: str
    category: str
    api_protocol: str
    api_base_url: str | None
    local: bool
    paid: bool
    free_tier_eligible: bool
    verified: bool
    health_status: str
    context_window: int | None
    streaming: bool
    tool_calling: bool
    vision: bool
    benchmark_score: float | None
    latency_ms: float | None
    quota_remaining: int | None
    quota_is_estimate: bool
    score: float = 0.0
    reason: str = ""


# ---------------------------------------------------------------------------
# Intelligent router
# ---------------------------------------------------------------------------


class IntelligentRouter:
    """Selects models based on capabilities, health, quota, privacy, and user prefs."""

    def __init__(
        self,
        registry: ProviderRegistry,
        *,
        verification_engine: VerificationEngine | None = None,
        benchmark_suite: CodingBenchmarkSuite | None = None,
    ) -> None:
        self.registry = registry
        self.verification_engine = verification_engine
        self.benchmark_suite = benchmark_suite
        self._last_decision: RoutingDecision | None = None
        self._benchmark_scores: dict[str, float] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def route(
        self,
        request: RoutingRequest,
    ) -> RoutingDecision:
        """Select the best provider/model for the given routing request.

        Never returns a paid provider unless ``request.allow_paid`` is True.
        In local-only mode, only local providers are considered.
        """
        self._last_decision = None

        # Build candidate list from registry.
        candidates = self._build_candidates(request)

        if not candidates:
            decision = RoutingDecision(
                provider_id="",
                model_id="",
                reason="no eligible provider found",
                considered=[],
                free_tier_eligible=False,
                local=False,
                paid=False,
                task_category=request.task_category,
            )
            self._last_decision = decision
            return decision

        # Score and rank candidates.
        scored = self._score_candidates(candidates, request)

        # Apply preferred provider/model if specified.
        chosen = self._apply_preferences(scored, request)

        if chosen is None:
            decision = RoutingDecision(
                provider_id="",
                model_id="",
                reason="no eligible provider satisfies the requested preferences",
                considered=[c for c in scored],
                free_tier_eligible=False,
                local=False,
                paid=False,
                task_category=request.task_category,
            )
            self._last_decision = decision
            return decision

        decision = RoutingDecision(
            provider_id=chosen.provider_id,
            model_id=chosen.model_id,
            reason=chosen.reason,
            considered=[c for c in scored],
            alternatives=[c for c in scored if c.provider_id != chosen.provider_id][:5],
            free_tier_eligible=chosen.free_tier_eligible,
            local=chosen.local,
            paid=chosen.paid,
            estimated_latency_ms=chosen.latency_ms,
            task_category=request.task_category,
        )
        self._last_decision = decision
        return decision

    def last_decision(self) -> RoutingDecision | None:
        return self._last_decision

    # ------------------------------------------------------------------
    # Candidate building
    # ------------------------------------------------------------------

    def _build_candidates(self, request: RoutingRequest) -> list[ProviderCandidate]:
        task_defaults = TASK_DEFAULTS.get(request.task_category, {})
        min_context = max(request.min_context_window, task_defaults.get("min_context_window", 0))
        prefer_local = request.prefer_local or task_defaults.get("prefer_local", False)

        candidates: list[ProviderCandidate] = []
        for record in self.registry.list_providers():
            # Free-only: exclude paid/card/trial unless explicit opt-in.
            if not request.allow_paid and not record.is_free_eligible():
                continue
            # Never auto-route paid/card/trial.
            if record.category in (ProviderCategory.CARD_REQUIRED,
                                   ProviderCategory.TRIAL_PROMOTIONAL,
                                   ProviderCategory.PAID):
                continue
            # Local-only mode.
            if request.local_only and not record.category in (
                ProviderCategory.LOCAL_INFERENCE,
                ProviderCategory.SELF_HOSTED,
            ):
                continue
            # Privacy restrict: prefer local/self-hosted; external still allowed
            # but ranked lower.
            if not record.enabled:
                continue

            for model_id, model in record.models.items():
                # Context window filter.
                if min_context > 0 and model.context_window is not None:
                    if model.context_window < min_context:
                        continue

                candidate = ProviderCandidate(
                    provider_id=record.provider_id,
                    model_id=model_id,
                    category=record.category,
                    api_protocol=record.api_protocol,
                    api_base_url=record.api_base_url,
                    local=record.category in (
                        ProviderCategory.LOCAL_INFERENCE,
                        ProviderCategory.SELF_HOSTED,
                    ),
                    paid=record.category == ProviderCategory.PAID,
                    free_tier_eligible=record.is_free_eligible(),
                    verified=model.verified,
                    health_status=record.health_status,
                    context_window=model.context_window,
                    streaming=record.streaming_support,
                    tool_calling=record.tool_calling_support,
                    vision=record.vision_support,
                    benchmark_score=None,
                    latency_ms=None,
                    quota_remaining=record.quota.remaining if record.quota else None,
                    quota_is_estimate=record.quota.remaining_is_estimate if record.quota else True,
                )
                candidates.append(candidate)

        return candidates

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------

    def _score_candidates(
        self,
        candidates: list[ProviderCandidate],
        request: RoutingRequest,
    ) -> list[ProviderCandidate]:
        task_defaults = TASK_DEFAULTS.get(request.task_category, {})
        prefer_local = request.prefer_local or task_defaults.get("prefer_local", False)
        privacy_restrict = request.privacy_restrict

        scored: list[ProviderCandidate] = []
        for c in candidates:
            score = 0.0
            reasons: list[str] = []

            # Verification status (hard gate: unverified providers score lower but
            # are not excluded -- verification is separate from routing).
            if c.verified:
                score += 40.0
                reasons.append("verified")
            else:
                score += 10.0
                reasons.append("unverified")

            # Health status.
            if c.health_status == HealthStatus.HEALTHY:
                score += 25.0
                reasons.append("healthy")
            elif c.health_status == HealthStatus.DEGRADED:
                score += 10.0
                reasons.append("degraded")
            elif c.health_status == HealthStatus.UNHEALTHY:
                score += 0.0
                reasons.append("unhealthy")
            else:
                score += 5.0
                reasons.append("unknown-health")

            # Local preference.
            if c.local and prefer_local:
                score += 20.0
                reasons.append("local-preferred")
            elif c.local and not prefer_local:
                score += 5.0
                reasons.append("local")

            # Privacy restriction: rank local/self-hosted higher.
            if privacy_restrict:
                if c.local:
                    score += 15.0
                    reasons.append("privacy-local")
                else:
                    score -= 10.0
                    reasons.append("privacy-external-penalty")

            # Capability bonuses for task-appropriate capabilities.
            if c.streaming:
                score += 5.0
            if c.tool_calling:
                score += 5.0
            if c.vision:
                score += 5.0

            # Context window (larger is better, up to need).
            if c.context_window is not None:
                score += min(c.context_window / 4096.0, 10.0)
                reasons.append(f"context-{c.context_window}")

            # Benchmark score (coding tasks) from externally-run benchmarks.
            benchmark_key = f"{c.provider_id}:{c.model_id}"
            benchmark_score = self._benchmark_scores.get(benchmark_key)
            if benchmark_score is not None:
                score += benchmark_score * 10.0
                reasons.append(f"benchmark-{benchmark_score:.2f}")

            # Quota: prefer providers with remaining quota.
            if c.quota_remaining is not None and c.quota_remaining > 0:
                score += 10.0
                reasons.append("quota-available")
            elif c.quota_remaining is not None and c.quota_remaining <= 0:
                score -= 20.0
                reasons.append("quota-exhausted")
            else:
                score += 5.0
                reasons.append("quota-unknown")

            # Latency: lower is better.
            if c.latency_ms is not None:
                score += max(0.0, 10.0 - c.latency_ms / 100.0)

            c.score = score
            c.reason = "; ".join(reasons)
            scored.append(c)

        scored.sort(key=lambda c: c.score, reverse=True)
        return scored

    # ------------------------------------------------------------------
    # Preferences
    # ------------------------------------------------------------------

    def _apply_preferences(
        self,
        candidates: list[ProviderCandidate],
        request: RoutingRequest,
    ) -> ProviderCandidate | None:
        # If a preferred provider/model is specified, try to match it exactly.
        if request.preferred_provider or request.preferred_model:
            for c in candidates:
                provider_match = (request.preferred_provider is None or
                                  c.provider_id == request.preferred_provider)
                model_match = (request.preferred_model is None or
                               c.model_id == request.preferred_model)
                if provider_match and model_match:
                    return c
            # Preferred provider/model not eligible -- fall through to best
            # available candidate.

        return candidates[0] if candidates else None

    # ------------------------------------------------------------------
    # Integration helpers
    # ------------------------------------------------------------------

    def update_benchmark_scores(self, suite_results: dict[str, float]) -> None:
        """Update candidate benchmark scores from a completed benchmark suite.

        ``suite_results`` maps ``"{provider_id}:{model_id}"`` to score (0.0-1.0).
        This is called externally after benchmarks run; the router does not
        execute benchmarks itself.
        """
        # Benchmark scores are applied at scoring time via _score_candidates.
        # This method stores them for reference; the actual integration happens
        # when candidates are scored after benchmark results are available.
        self._benchmark_scores = dict(suite_results)

    def get_routing_explanation(self) -> dict[str, Any]:
        """Return a human-readable explanation of the last routing decision."""
        if self._last_decision is None:
            return {"decision": "no routing decision yet"}
        return {
            "provider": self._last_decision.provider_id,
            "model": self._last_decision.model_id,
            "reason": self._last_decision.reason,
            "free_tier_eligible": self._last_decision.free_tier_eligible,
            "local": self._last_decision.local,
            "paid": self._last_decision.paid,
            "task_category": self._last_decision.task_category,
            "alternative_count": len(self._last_decision.alternatives),
        }
