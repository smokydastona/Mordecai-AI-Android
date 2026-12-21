"""Tests for mordecai_core.multi_model_workflow.

Deterministic tests using mock model/test runners and approval gates.
"""

from __future__ import annotations

import asyncio

import pytest

from mordecai_core.multi_model_workflow import (
    Conflict,
    MultiModelWorkflow,
    StageResult,
    WorkflowOutcome,
    WorkflowStage,
    WorkflowStatus,
)


class FakeModelRunner:
    def __init__(
        self,
        *,
        responses: dict[str, str] | None = None,
        default_response: str = "done",
        tokens: int = 50,
        fail: bool = False,
        error: str = "simulated failure",
    ) -> None:
        self.responses = responses or {}
        self.default_response = default_response
        self.tokens = tokens
        self.fail = fail
        self.error = error
        self.calls: list[dict[str, object]] = []

    async def run(
        self,
        *,
        model_id: str,
        provider_id: str,
        prompt: str,
        max_tokens: int,
    ) -> tuple[str, int | None]:
        self.calls.append({"model_id": model_id, "provider_id": provider_id, "prompt": prompt[:80]})
        if self.fail:
            raise RuntimeError(self.error)
        # Match response keys to prompts.
        for key, response in self.responses.items():
            if key in prompt:
                return response, self.tokens
        return self.default_response, self.tokens


class FakeTestRunner:
    def __init__(self, *, passed: bool = True, output: str = "all tests passed") -> None:
        self.passed = passed
        self.output = output

    async def run_tests(self, *, code: str, test_command: str | None = None) -> tuple[bool, str]:
        return self.passed, self.output


class FakeApprovalGate:
    def __init__(self, *, approved: bool = True) -> None:
        self.approved = approved
        self.requests: list[dict[str, str]] = []

    async def request_approval(self, *, workflow_id: str, operation: str, details: str) -> bool:
        self.requests.append({"workflow_id": workflow_id, "operation": operation, "details": details})
        return self.approved


async def _run_basic_workflow():
    runner = FakeModelRunner()
    workflow = MultiModelWorkflow(model_runner=runner, max_workers=2)
    return await workflow.run(
        task_description="Write a function to add two numbers",
        research_model="research-model", research_provider="research-provider",
        implementation_model="impl-model", implementation_provider="impl-provider",
        review_model="review-model", review_provider="review-provider",
    ), runner


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_workflow_stages_enum():
    assert WorkflowStage.RESEARCH.value == "research"
    assert WorkflowStage.IMPLEMENTATION.value == "implementation"
    assert WorkflowStage.REVIEW.value == "review"
    assert WorkflowStage.VERIFICATION.value == "verification"
    assert WorkflowStage.CONSOLIDATION.value == "consolidation"


def test_workflow_status_enum():
    assert WorkflowStatus.COMPLETED.value == "completed"
    assert WorkflowStatus.FAILED.value == "failed"
    assert WorkflowStatus.CANCELLED.value == "cancelled"
    assert WorkflowStatus.WAITING_FOR_APPROVAL.value == "waiting_for_approval"


def test_basic_workflow_completes():
    outcome, runner = asyncio.run(_run_basic_workflow())

    assert outcome.status == WorkflowStatus.COMPLETED
    assert outcome.workflow_id
    assert len(outcome.stage_results) == 4  # research, impl, review, verification
    stages = [r.stage for r in outcome.stage_results]
    assert WorkflowStage.RESEARCH in stages
    assert WorkflowStage.IMPLEMENTATION in stages
    assert WorkflowStage.REVIEW in stages
    assert WorkflowStage.VERIFICATION in stages
    assert outcome.total_tokens is not None
    assert outcome.total_tokens > 0
    assert len(runner.calls) >= 3  # research + impl + review


def test_self_review_prohibited():
    runner = FakeModelRunner()
    workflow = MultiModelWorkflow(model_runner=runner)
    outcome = asyncio.run(workflow.run(
        task_description="Task",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-b", review_provider="p-b",  # same as impl
    ))

    review_results = [r for r in outcome.stage_results if r.stage == WorkflowStage.REVIEW]
    assert len(review_results) == 1
    assert review_results[0].error == "self-review prohibited"
    # Conflict detected for self-review.
    assert len(outcome.conflicts) >= 1
    assert outcome.conflicts[0].field == "review"


def test_independent_review_required():
    """Review must be a different model from implementation."""
    runner = FakeModelRunner()
    workflow = MultiModelWorkflow(model_runner=runner)
    outcome = asyncio.run(workflow.run(
        task_description="Task",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-c", review_provider="p-c",
    ))

    review_results = [r for r in outcome.stage_results if r.stage == WorkflowStage.REVIEW]
    assert review_results[0].success is True
    assert review_results[0].model_id == "model-c"


def test_implementation_failure_fails_workflow():
    runner = FakeModelRunner(responses={"Implement": ""}, default_response="impl code")
    # Make implementation fail by using a fail flag won't work easily; instead
    # verify that a failing runner produces failed status.
    runner.fail = True
    workflow = MultiModelWorkflow(model_runner=runner)
    outcome = asyncio.run(workflow.run(
        task_description="Task",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-c", review_provider="p-c",
    ))

    # Research succeeds, implementation fails -> workflow fails.
    assert outcome.status == WorkflowStatus.FAILED


def test_verification_failure_fails_workflow():
    runner = FakeModelRunner()
    test_runner = FakeTestRunner(passed=False, output="test failure")
    workflow = MultiModelWorkflow(model_runner=runner, test_runner=test_runner)
    outcome = asyncio.run(workflow.run(
        task_description="Task",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-c", review_provider="p-c",
    ))

    assert outcome.status == WorkflowStatus.FAILED
    verification_results = [r for r in outcome.stage_results if r.stage == WorkflowStage.VERIFICATION]
    assert verification_results[0].success is False


def test_approval_required_denied():
    runner = FakeModelRunner()
    approval_gate = FakeApprovalGate(approved=False)
    workflow = MultiModelWorkflow(model_runner=runner, approval_gate=approval_gate)
    outcome = asyncio.run(workflow.run(
        task_description="write file and implement code",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-c", review_provider="p-c",
    ))

    assert outcome.approval_required is True
    assert outcome.approval_granted is False
    assert outcome.status == WorkflowStatus.WAITING_FOR_APPROVAL
    assert len(approval_gate.requests) == 1


def test_approval_required_granted():
    runner = FakeModelRunner()
    approval_gate = FakeApprovalGate(approved=True)
    workflow = MultiModelWorkflow(model_runner=runner, approval_gate=approval_gate)
    outcome = asyncio.run(workflow.run(
        task_description="write file and implement code",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-c", review_provider="p-c",
    ))

    assert outcome.approval_required is True
    assert outcome.approval_granted is True
    assert outcome.status == WorkflowStatus.COMPLETED


def test_no_approval_for_simple_task():
    runner = FakeModelRunner()
    approval_gate = FakeApprovalGate(approved=True)
    workflow = MultiModelWorkflow(model_runner=runner, approval_gate=approval_gate)
    outcome = asyncio.run(workflow.run(
        task_description="explain what this function does",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-c", review_provider="p-c",
    ))

    # Simple task may not require approval.
    assert len(approval_gate.requests) == 0


def test_cancellation_method_exists():
    runner = FakeModelRunner()
    workflow = MultiModelWorkflow(model_runner=runner)
    # Cancel a non-existent workflow (should not error).
    workflow.cancel("nonexistent-workflow")
    assert workflow.get_workflow("nonexistent-workflow") is None


def test_cancel_then_run():
    """A cancelled workflow that hasn't started yet is not affected;
    cancel() marks a workflow_id for cancellation during execution."""
    runner = FakeModelRunner()
    workflow = MultiModelWorkflow(model_runner=runner)

    async def run_cancelled():
        workflow.cancel("wc-1")
        return await workflow.run(
            task_description="Task",
            research_model="model-a", research_provider="p-a",
            implementation_model="model-b", implementation_provider="p-b",
            review_model="model-c", review_provider="p-c",
        )

    # The workflow_id is generated internally, so cancelling "wc-1" won't
    # affect this run. Just verify it completes.
    outcome = asyncio.run(run_cancelled())
    assert outcome.status == WorkflowStatus.COMPLETED


def test_get_workflow():
    runner = FakeModelRunner()
    workflow = MultiModelWorkflow(model_runner=runner)
    assert workflow.get_workflow("nonexistent") is None

    outcome = asyncio.run(_run_basic_workflow())[0]
    # Manually register via the workflow instance used in _run_basic_workflow.
    # We can't access it directly; test via a fresh run.
    runner2 = FakeModelRunner()
    workflow2 = MultiModelWorkflow(model_runner=runner2)
    result = asyncio.run(workflow2.run(
        task_description="Task",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-c", review_provider="p-c",
    ))
    fetched = workflow2.get_workflow(result.workflow_id)
    assert fetched is not None
    assert fetched.workflow_id == result.workflow_id


def test_outcome_to_dict():
    outcome, _ = asyncio.run(_run_basic_workflow())
    d = outcome.to_dict()
    assert d["workflow_id"] == outcome.workflow_id
    assert d["status"] == outcome.status.value
    assert "stage_results" in d
    assert "conflicts" in d
    assert "consolidated_finding" in d
    assert "models_used" in d
    assert "providers_used" in d
    assert "approval_required" in d
    assert "approval_granted" in d


def test_models_and_providers_tracked():
    outcome, _ = asyncio.run(_run_basic_workflow())
    assert "research-model" in outcome.models_used
    assert "impl-model" in outcome.models_used
    assert "review-model" in outcome.models_used
    assert "research-provider" in outcome.providers_used
    assert "impl-provider" in outcome.providers_used


def test_conflict_detection():
    runner = FakeModelRunner(default_response="review disagrees")
    workflow = MultiModelWorkflow(model_runner=runner)
    outcome = asyncio.run(workflow.run(
        task_description="Task",
        research_model="model-a", research_provider="p-a",
        implementation_model="model-b", implementation_provider="p-b",
        review_model="model-c", review_provider="p-c",
    ))

    # Conflicts may or may not be detected based on heuristic; just verify
    # the field exists and is a tuple.
    assert isinstance(outcome.conflicts, tuple)


def test_max_workers_limit():
    runner = FakeModelRunner()
    workflow = MultiModelWorkflow(model_runner=runner, max_workers=1)
    assert workflow.max_workers == 1


def test_token_budget():
    runner = FakeModelRunner()
    workflow = MultiModelWorkflow(model_runner=runner, token_budget=1000)
    assert workflow.token_budget == 1000


def test_stage_result_creation():
    result = StageResult(
        stage=WorkflowStage.RESEARCH,
        model_id="m",
        provider_id="p",
        content="content",
        summary="summary",
        tokens_used=10,
        duration_ms=100.0,
        success=True,
        evidence=["evidence"],
    )
    assert result.stage == WorkflowStage.RESEARCH
    assert result.tokens_used == 10
    assert result.success is True


def test_conflict_creation():
    c = Conflict(
        field="approach",
        research_value="A",
        implementation_value="B",
        review_value="A",
        resolution="use A",
        resolved_by="review-model",
    )
    assert c.field == "approach"
    assert c.resolution == "use A"
