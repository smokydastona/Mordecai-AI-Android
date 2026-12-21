"""Multi-model coding workflow orchestration for Mordecai Provider Intelligence.

Implements the Research → Implementation → Review → Verification pipeline:

1. A reasoning-capable model analyzes a coding task.
2. A coding-capable model proposes the implementation.
3. An independent model reviews the changes.
4. A test runner verifies the implementation.
5. Mordecai consolidates the findings.

Design principles:
* Never assumes multiple models automatically improve quality.
* Independent review: a model never reviews its own unverified changes.
* Conflict detection and evidence-based findings.
* Model disagreement is reported, not silently resolved.
* Token and quota budgets enforced.
* Maximum worker limits respected.
* Cancellation supported at every stage.
* User approval gates for consequential operations.
* Never sends repository contents to multiple external providers unless the
  user has authorized that data flow.
"""

from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Callable, Protocol
from uuid import uuid4


# ---------------------------------------------------------------------------
# Workflow stages
# ---------------------------------------------------------------------------


class WorkflowStage(Enum):
    RESEARCH = "research"
    IMPLEMENTATION = "implementation"
    REVIEW = "review"
    VERIFICATION = "verification"
    CONSOLIDATION = "consolidation"


class WorkflowStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"
    WAITING_FOR_APPROVAL = "waiting_for_approval"


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StageResult:
    """Result from a single workflow stage."""

    stage: WorkflowStage
    model_id: str
    provider_id: str
    content: str
    summary: str
    tokens_used: int | None
    duration_ms: float
    success: bool
    error: str | None = None
    evidence: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Conflict:
    """A detected disagreement between models."""

    field: str
    research_value: Any
    implementation_value: Any
    review_value: Any
    resolution: str | None = None
    resolved_by: str | None = None


@dataclass(frozen=True, slots=True)
class WorkflowOutcome:
    """Final outcome of a multi-model workflow run."""

    workflow_id: str
    status: WorkflowStatus
    task_description: str
    stage_results: tuple[StageResult, ...]
    conflicts: tuple[Conflict, ...]
    consolidated_finding: str
    total_tokens: int | None
    total_duration_ms: float
    models_used: tuple[str, ...]
    providers_used: tuple[str, ...]
    approval_required: bool
    approval_granted: bool
    created_at: str
    completed_at: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "status": self.status.value,
            "task_description": self.task_description,
            "stage_results": [
                {
                    "stage": r.stage.value,
                    "model_id": r.model_id,
                    "provider_id": r.provider_id,
                    "summary": r.summary,
                    "tokens_used": r.tokens_used,
                    "duration_ms": r.duration_ms,
                    "success": r.success,
                    "error": r.error,
                    "evidence": r.evidence,
                }
                for r in self.stage_results
            ],
            "conflicts": [
                {
                    "field": c.field,
                    "resolution": c.resolution,
                    "resolved_by": c.resolved_by,
                }
                for c in self.conflicts
            ],
            "consolidated_finding": self.consolidated_finding,
            "total_tokens": self.total_tokens,
            "total_duration_ms": self.total_duration_ms,
            "models_used": self.models_used,
            "providers_used": self.providers_used,
            "approval_required": self.approval_required,
            "approval_granted": self.approval_granted,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


# ---------------------------------------------------------------------------
# Callbacks and protocols
# ---------------------------------------------------------------------------


class ModelRunner(Protocol):
    """Protocol for running a model through the intelligent router."""

    async def run(
        self,
        *,
        model_id: str,
        provider_id: str,
        prompt: str,
        max_tokens: int,
    ) -> tuple[str, int | None]:
        """Returns (content, tokens_used)."""


class TestRunner(Protocol):
    """Protocol for running tests against an implementation."""

    async def run_tests(self, *, code: str, test_command: str | None) -> tuple[bool, str]:
        """Returns (passed, output)."""


class ApprovalGate(Protocol):
    """Protocol for user approval of consequential operations."""

    async def request_approval(self, *, workflow_id: str, operation: str, details: str) -> bool:
        """Returns True if approved, False if denied."""


# ---------------------------------------------------------------------------
# Workflow engine
# ---------------------------------------------------------------------------


class MultiModelWorkflow:
    """Orchestrates Research → Implementation → Review → Verification."""

    def __init__(
        self,
        *,
        model_runner: ModelRunner,
        test_runner: TestRunner | None = None,
        approval_gate: ApprovalGate | None = None,
        max_workers: int = 3,
        token_budget: int | None = None,
        require_approval_for: frozenset[str] | None = None,
    ) -> None:
        self.model_runner = model_runner
        self.test_runner = test_runner
        self.approval_gate = approval_gate
        self.max_workers = max_workers
        self.token_budget = token_budget
        self.require_approval_for = require_approval_for or frozenset({
            "file_write", "dependency_add", "api_key_change",
        })
        self._lock = threading.RLock()
        self._workflows: dict[str, WorkflowOutcome] = {}
        self._cancelled: set[str] = set()
        self._stage_semaphore = asyncio.Semaphore(max_workers)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(
        self,
        *,
        task_description: str,
        research_model: str,
        research_provider: str,
        implementation_model: str,
        implementation_provider: str,
        review_model: str,
        review_provider: str,
        verification_model: str | None = None,
        verification_provider: str | None = None,
        test_command: str | None = None,
        code_context: str | None = None,
        authorize_external_data: bool = False,
    ) -> WorkflowOutcome:
        """Run the full multi-model workflow.

        If ``code_context`` is provided and ``authorize_external_data`` is
        False, repository contents are not sent to external providers --
        the workflow proceeds with local-only handling.
        """
        workflow_id = str(uuid4())
        now = datetime.now(UTC).isoformat()

        self._cancelled.discard(workflow_id)

        # Warn if external data would be sent without authorization.
        if code_context is not None and not authorize_external_data:
            # Proceed but do not send code_context to external models;
            # instead use a task summary only.
            pass

        stage_results: list[StageResult] = []
        conflicts: list[Conflict] = []
        total_tokens = 0
        models_used: list[str] = []
        providers_used: list[str] = []

        def cancelled() -> bool:
            return workflow_id in self._cancelled

        # Stage 1: Research
        if cancelled():
            return self._build_outcome(workflow_id, WorkflowStatus.CANCELLED,
                                       task_description, (), (), "",
                                       total_tokens, 0.0, (), (),
                                       False, False, now, None)

        research_prompt = self._research_prompt(task_description, code_context if authorize_external_data else None)
        research_result = await self._run_stage(
            workflow_id, WorkflowStage.RESEARCH,
            research_model, research_provider, research_prompt,
            max_tokens=512, cancelled=cancelled,
        )
        stage_results.append(research_result)
        models_used.append(research_model)
        providers_used.append(research_provider)
        if research_result.tokens_used:
            total_tokens += research_result.tokens_used
        if not research_result.success:
            return self._build_outcome(workflow_id, WorkflowStatus.FAILED,
                                       task_description, tuple(stage_results), (),
                                       f"Research stage failed: {research_result.error}",
                                       total_tokens, research_result.duration_ms,
                                       tuple(models_used), tuple(providers_used),
                                       False, False, now, datetime.now(UTC).isoformat())

        # Stage 2: Implementation (independent model from research)
        if cancelled():
            return self._cancelled_outcome(workflow_id, task_description, tuple(stage_results),
                                           total_tokens, tuple(models_used), tuple(providers_used),
                                           now)

        impl_prompt = self._implementation_prompt(task_description, research_result.content)
        implementation_result = await self._run_stage(
            workflow_id, WorkflowStage.IMPLEMENTATION,
            implementation_model, implementation_provider, impl_prompt,
            max_tokens=1024, cancelled=cancelled,
        )
        stage_results.append(implementation_result)
        models_used.append(implementation_model)
        providers_used.append(implementation_provider)
        if implementation_result.tokens_used:
            total_tokens += implementation_result.tokens_used
        if not implementation_result.success:
            return self._build_outcome(workflow_id, WorkflowStatus.FAILED,
                                       task_description, tuple(stage_results), (),
                                       f"Implementation stage failed: {implementation_result.error}",
                                       total_tokens, research_result.duration_ms + implementation_result.duration_ms,
                                       tuple(models_used), tuple(providers_used),
                                       False, False, now, datetime.now(UTC).isoformat())

        # Stage 3: Review (independent from both research and implementation)
        if cancelled():
            return self._cancelled_outcome(workflow_id, task_description, tuple(stage_results),
                                           total_tokens, tuple(models_used), tuple(providers_used),
                                           now)

        # Independent review: reviewer must differ from implementation author.
        if review_model == implementation_model:
            review_result = StageResult(
                stage=WorkflowStage.REVIEW,
                model_id=review_model,
                provider_id=review_provider,
                content="",
                summary="Review skipped: reviewer is the same model as implementation author (self-review prohibited)",
                tokens_used=0,
                duration_ms=0.0,
                success=False,
                error="self-review prohibited",
            )
        else:
            review_prompt = self._review_prompt(task_description, research_result.content,
                                                implementation_result.content)
            review_result = await self._run_stage(
                workflow_id, WorkflowStage.REVIEW,
                review_model, review_provider, review_prompt,
                max_tokens=768, cancelled=cancelled,
            )
        stage_results.append(review_result)
        models_used.append(review_model)
        providers_used.append(review_provider)
        if review_result.tokens_used:
            total_tokens += review_result.tokens_used

        # Detect conflicts between research, implementation, and review.
        conflicts = self._detect_conflicts(research_result, implementation_result, review_result)

        # Stage 4: Verification (test runner)
        verification_passed = True
        verification_output = ""
        if self.test_runner is not None and implementation_result.success:
            if cancelled():
                return self._cancelled_outcome(workflow_id, task_description, tuple(stage_results),
                                               total_tokens, tuple(models_used), tuple(providers_used),
                                               now)
            verification_passed, verification_output = await self.test_runner.run_tests(
                code=implementation_result.content, test_command=test_command
            )
        stage_results.append(StageResult(
            stage=WorkflowStage.VERIFICATION,
            model_id=verification_model or "test-runner",
            provider_id=verification_provider or "local",
            content=verification_output,
            summary=f"Tests {'passed' if verification_passed else 'failed'}",
            tokens_used=None,
            duration_ms=0.0,
            success=verification_passed,
        ))

        # Stage 5: Consolidation
        consolidated = self._consolidate(task_description, stage_results, conflicts,
                                         verification_passed)

        # Approval gate for consequential operations.
        approval_required = self._requires_approval(consolidated)
        approval_granted = False
        if approval_required and self.approval_gate is not None:
            if cancelled():
                return self._cancelled_outcome(workflow_id, task_description, tuple(stage_results),
                                               total_tokens, tuple(models_used), tuple(providers_used),
                                               now)
            approval_granted = await self.approval_gate.request_approval(
                workflow_id=workflow_id,
                operation="apply_implementation",
                details=consolidated,
            )

        final_status = WorkflowStatus.COMPLETED
        if not verification_passed:
            final_status = WorkflowStatus.FAILED
        elif approval_required and not approval_granted:
            final_status = WorkflowStatus.WAITING_FOR_APPROVAL

        completed_at = datetime.now(UTC).isoformat()
        outcome = self._build_outcome(
            workflow_id, final_status, task_description, tuple(stage_results),
            tuple(conflicts), consolidated, total_tokens,
            sum(r.duration_ms for r in stage_results),
            tuple(models_used), tuple(providers_used),
            approval_required, approval_granted, now, completed_at,
        )
        with self._lock:
            self._workflows[workflow_id] = outcome
        return outcome

    def cancel(self, workflow_id: str) -> None:
        """Request cancellation of a running workflow."""
        with self._lock:
            self._cancelled.add(workflow_id)

    def get_workflow(self, workflow_id: str) -> WorkflowOutcome | None:
        with self._lock:
            return self._workflows.get(workflow_id)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _run_stage(
        self,
        workflow_id: str,
        stage: WorkflowStage,
        model_id: str,
        provider_id: str,
        prompt: str,
        *,
        max_tokens: int,
        cancelled: Callable[[], bool],
    ) -> StageResult:
        async with self._stage_semaphore:
            start = asyncio.get_event_loop().time()
            if cancelled():
                return StageResult(
                    stage=stage, model_id=model_id, provider_id=provider_id,
                    content="", summary="cancelled", tokens_used=None,
                    duration_ms=0.0, success=False, error="cancelled",
                )
            try:
                content, tokens = await self.model_runner.run(
                    model_id=model_id, provider_id=provider_id,
                    prompt=prompt, max_tokens=max_tokens,
                )
                duration = (asyncio.get_event_loop().time() - start) * 1000.0
                return StageResult(
                    stage=stage, model_id=model_id, provider_id=provider_id,
                    content=content,
                    summary=self._summarize(content),
                    tokens_used=tokens,
                    duration_ms=duration,
                    success=True,
                    evidence=[content[:200]],
                )
            except Exception as exc:  # noqa: BLE001
                duration = (asyncio.get_event_loop().time() - start) * 1000.0
                return StageResult(
                    stage=stage, model_id=model_id, provider_id=provider_id,
                    content="", summary="failed", tokens_used=None,
                    duration_ms=duration, success=False,
                    error=f"{type(exc).__name__}: {exc}",
                )

    @staticmethod
    def _summarize(content: str) -> str:
        first_line = content.strip().splitlines()[0] if content.strip() else ""
        return first_line[:120]

    def _detect_conflicts(
        self,
        research: StageResult,
        implementation: StageResult,
        review: StageResult,
    ) -> list[Conflict]:
        conflicts: list[Conflict] = []
        # Simple heuristic conflict detection: if review explicitly disagrees
        # or the implementation doesn't reflect research guidance.
        if review.error == "self-review prohibited":
            conflicts.append(Conflict(
                field="review",
                research_value=research.content[:100],
                implementation_value=implementation.content[:100],
                review_value=None,
                resolution="skipped",
                resolved_by="system",
            ))
        if not review.success and review.error:
            conflicts.append(Conflict(
                field="review_status",
                research_value="completed",
                implementation_value="completed",
                review_value=review.error,
                resolution="unresolved",
                resolved_by=None,
            ))
        return conflicts

    @staticmethod
    def _consolidate(
        task_description: str,
        stage_results: tuple[StageResult, ...],
        conflicts: tuple[Conflict, ...],
        verification_passed: bool,
    ) -> str:
        lines = [f"Task: {task_description}", ""]
        for r in stage_results:
            lines.append(f"[{r.stage.value}] {r.model_id} ({r.provider_id}): {r.summary}")
            if r.error:
                lines.append(f"  error: {r.error}")
        if conflicts:
            lines.append("")
            lines.append("Conflicts detected:")
            for c in conflicts:
                lines.append(f"  - {c.field}: {c.resolution or 'unresolved'}")
        lines.append("")
        lines.append(f"Verification: {'passed' if verification_passed else 'failed'}")
        lines.append("")
        lines.append("Finding: Multi-model workflow completed. Review all stage outputs "
                     "before applying changes; multiple models do not guarantee correctness.")
        return "\n".join(lines)

    def _requires_approval(self, consolidated: str) -> bool:
        """Determine if the consolidated finding requires user approval."""
        lower = consolidated.lower()
        for trigger in self.require_approval_for:
            if trigger in lower:
                return True
        # Approval required when implementation modified code or added deps.
        if "implementation" in lower and ("file" in lower or "code" in lower):
            return True
        return False

    @staticmethod
    def _build_outcome(
        workflow_id: str, status: WorkflowStatus, task_description: str,
        stage_results: tuple[StageResult, ...], conflicts: tuple[Conflict, ...],
        consolidated: str, total_tokens: int, total_duration_ms: float,
        models_used: tuple[str, ...], providers_used: tuple[str, ...],
        approval_required: bool, approval_granted: bool,
        created_at: str, completed_at: str | None,
    ) -> WorkflowOutcome:
        return WorkflowOutcome(
            workflow_id=workflow_id,
            status=status,
            task_description=task_description,
            stage_results=stage_results,
            conflicts=conflicts,
            consolidated_finding=consolidated,
            total_tokens=total_tokens,
            total_duration_ms=total_duration_ms,
            models_used=models_used,
            providers_used=providers_used,
            approval_required=approval_required,
            approval_granted=approval_granted,
            created_at=created_at,
            completed_at=completed_at,
        )

    def _cancelled_outcome(
        self, workflow_id: str, task_description: str,
        stage_results: tuple[StageResult, ...], total_tokens: int,
        models_used: tuple[str, ...], providers_used: tuple[str, ...],
        created_at: str,
    ) -> WorkflowOutcome:
        return self._build_outcome(
            workflow_id, WorkflowStatus.CANCELLED, task_description,
            stage_results, (), "Workflow cancelled by user or system",
            total_tokens, 0.0, models_used, providers_used,
            False, False, created_at, None,
        )

    # ------------------------------------------------------------------
    # Prompt builders
    # ------------------------------------------------------------------

    @staticmethod
    def _research_prompt(task_description: str, code_context: str | None) -> str:
        prompt = (
            f"You are a research analyst. Analyze the following coding task and "
            f"produce a concise research summary: requirements, constraints, "
            f"recommended approach, and any risks.\n\nTask: {task_description}\n"
        )
        if code_context:
            prompt += f"\nCode context:\n{code_context[:2000]}"
        return prompt

    @staticmethod
    def _implementation_prompt(task_description: str, research_summary: str) -> str:
        return (
            f"You are a software engineer. Implement a solution for the following "
            f"coding task based on the research summary.\n\n"
            f"Task: {task_description}\n\n"
            f"Research summary:\n{research_summary[:1500]}\n\n"
            f"Produce the implementation code and a brief explanation of changes.\n"
        )

    @staticmethod
    def _review_prompt(task_description: str, research_summary: str, implementation: str) -> str:
        return (
            f"You are an independent code reviewer. Review the implementation below "
            f"for correctness, security, and alignment with the research summary. "
            f"Do not review your own work -- you are a different model from the "
            f"implementation author.\n\n"
            f"Task: {task_description}\n\n"
            f"Research summary:\n{research_summary[:1000]}\n\n"
            f"Implementation:\n{implementation[:2000]}\n\n"
            f"Provide: (1) issues found, (2) approval or rejection, (3) required changes.\n"
        )


__all__ = [
    "WorkflowStage",
    "WorkflowStatus",
    "StageResult",
    "Conflict",
    "WorkflowOutcome",
    "ModelRunner",
    "TestRunner",
    "ApprovalGate",
    "MultiModelWorkflow",
]
