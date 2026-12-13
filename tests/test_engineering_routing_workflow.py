"""Phases 3-4: model routing rules + coding workflow evidence gates."""
import pytest

from mordecai.engineering.routing import (
    ModelRouter, RoutingRequirements, device_can_run_model, hosted_profile,
    ollama_profile, openai_compatible_profile, parse_models_payload,
    rule_based_profile,
)
from mordecai.engineering.workflow import (
    REPAIR_CYCLE, CodingTask, Evidence, WorkflowError,
)


# -- routing ---------------------------------------------------------------
def test_never_silently_picks_paid():
    router = ModelRouter([rule_based_profile(), hosted_profile("groq", "llama-test")])
    decision = router.choose(RoutingRequirements())
    assert decision.provider == "rule-based"
    decision2 = router.choose(RoutingRequirements(allow_paid=True, prefer_local=False))
    assert decision2.provider in {"rule-based", "groq"}  # explicit opt-in recorded
    assert decision2.allow_paid is True


def test_paid_only_candidate_raises_not_fallback():
    router = ModelRouter([hosted_profile("paid-only")])
    with pytest.raises(LookupError):
        router.choose(RoutingRequirements())


def test_prefer_local_and_capability_filter():
    router = ModelRouter([
        openai_compatible_profile(base_url="http://x", model="m", paid=True),
        ollama_profile(model="qwen"),
        rule_based_profile(),
    ])
    d = router.choose(RoutingRequirements(prefer_local=True, requires_tool_calling=True))
    assert d.provider == "ollama"
    d2 = router.choose(RoutingRequirements(offline_only=True))
    assert d2.provider in {"ollama", "rule-based"}


def test_context_requirement_excludes_small():
    router = ModelRouter([ollama_profile()])  # 32k
    with pytest.raises(LookupError):
        router.choose(RoutingRequirements(min_context_window=999_000))


def test_parse_models_and_device_fit():
    assert parse_models_payload({"data": [{"id": "a"}, {"id": "b"}]}) == ["a", "b"]
    assert parse_models_payload({"models": [{"name": "qwen:7b"}]}) == ["qwen:7b"]
    assert device_can_run_model(2.0, 4096, 8.0)["fits"] is True
    assert device_can_run_model(30.0, 32768, 3.0)["fits"] is False
    assert device_can_run_model(4.0, 8192, None)["fits"] is False


# -- workflow ---------------------------------------------------------------
def _task() -> CodingTask:
    task = CodingTask(task_id="t1", goal="fix crash", repair_mode=True)
    task.plan_repair("crash on start")
    return task


def _drive(task: CodingTask, upto: str) -> None:
    for stage in REPAIR_CYCLE:
        if REPAIR_CYCLE.index(stage) > REPAIR_CYCLE.index(upto):
            break
        sid = f"repair-{stage}"
        step = next(s for s in task.steps if s.step_id == sid)
        task.attach_evidence(sid, Evidence("test_execution", f"{stage} evidence"), role=step.role)
        task.complete(sid, role=step.role)
        task.verify(sid, verifier_role="verifier" if step.role != "verifier" else "operator",
                    evidence_summary="independent check")


def test_repair_order_enforced():
    task = _task()
    with pytest.raises(WorkflowError):
        task.attach_evidence("repair-fix", Evidence("test_execution", "x"), role="developer")
        task.complete("repair-fix", role="developer")


def test_author_cannot_self_verify():
    task = _task()
    task.attach_evidence("repair-reproduce", Evidence("reproduction", "crash reproduced"), role="debugger")
    task.complete("repair-reproduce", role="debugger")
    with pytest.raises(WorkflowError):
        task.verify("repair-reproduce", verifier_role="debugger", evidence_summary="ok")


def test_verification_needs_executed_evidence():
    task = CodingTask(task_id="t2", goal="docs tweak")
    task.add_step("s1", "Write docs", "documentation_engineer")
    task.attach_evidence("s1", Evidence("manual_observation", "looked fine"), role="documentation_engineer")
    task.complete("s1", role="documentation_engineer")
    with pytest.raises(WorkflowError):
        task.verify("s1", verifier_role="verifier", evidence_summary="ok")


def test_full_repair_cycle_reaches_commit_gate():
    task = _task()
    _drive(task, "diff_review")
    gate = task.commit_gate()
    assert gate["allowed"] is True and gate["verified"] == len(REPAIR_CYCLE)


def test_commit_gate_blocks_incomplete():
    task = _task()
    assert task.commit_gate()["allowed"] is False
