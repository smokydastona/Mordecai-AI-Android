"""Phases 3-4: model routing rules + coding workflow evidence gates."""
import json

import pytest

from mordecai.engineering.routing import (
    ModelRouter, ProviderExecutionError, RoutingRequirements, chat_completion,
    device_can_run_model, hosted_profile, ollama_profile,
    openai_compatible_profile, parse_models_payload, probe_provider,
    ProviderProfile,
    rule_based_profile,
)
from mordecai.engineering.workflow import (
    REPAIR_CYCLE, CodingTask, Evidence, TaskState, WorkflowError,
)
from mordecai.engineering.verification import (
    Level, VerificationRecord, has_successful_task_verification,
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


def test_openai_compatible_capabilities_are_explicit():
    unknown = openai_compatible_profile(base_url="http://x", model="m")
    assert unknown.streaming is False
    assert unknown.tool_calling is False
    assert unknown.vision is False

    configured = openai_compatible_profile(base_url="http://x", model="m",
                                           streaming=True, tool_calling=True, vision=True)
    assert configured.streaming is True
    assert configured.tool_calling is True
    assert configured.vision is True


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
def test_canonical_task_state_transition_and_invalid_rejection():
    task = CodingTask(task_id="state-1", goal="implement state machine")
    assert task.state == TaskState.CREATED
    assert task.transition_to(TaskState.QUEUED) == TaskState.QUEUED
    assert task.transition_to(TaskState.INSPECTING) == TaskState.INSPECTING
    assert task.transition_to(TaskState.PLANNING) == TaskState.PLANNING
    with pytest.raises(WorkflowError, match="invalid task transition"):
        task.transition_to(TaskState.COMPLETED)


def test_only_verifier_can_complete_task(tmp_path):
    task = CodingTask(task_id="state-2", goal="require verified completion")
    for state in (
        TaskState.QUEUED,
        TaskState.INSPECTING,
        TaskState.PLANNING,
        TaskState.EXECUTING,
        TaskState.VERIFYING,
    ):
        task.transition_to(state)

    with pytest.raises(WorkflowError, match="only the verifier may complete a task"):
        task.transition_to(TaskState.COMPLETED, role="operator")

    assert task.state == TaskState.VERIFYING
    task.record_verification(_successful_verification("state-2"))
    task.save(tmp_path / "state-2.json")
    assert task.transition_to(TaskState.COMPLETED, role="verifier") == TaskState.COMPLETED
    restored = CodingTask.from_dict(task.to_dict())
    assert restored.has_valid_completion
    with pytest.raises(WorkflowError, match="only the verifier may complete a task"):
        task.transition_to(TaskState.COMPLETED, role="operator")


def _successful_verification(task_id: str, **overrides) -> VerificationRecord:
    values = {
        "level": Level.EXECUTION,
        "name": "pytest",
        "passed": True,
        "task_id": task_id,
        "command": ["python", "-m", "pytest", "-q"],
        "exit_code": 0,
        "started_at": 100.0,
        "ended_at": 101.0,
        "timeout_status": False,
        "executor_identity": "verifier",
    }
    values.update(overrides)
    return VerificationRecord(**values)


def _verifying_task(task_id: str) -> CodingTask:
    task = CodingTask(task_id=task_id, goal="verify task completion")
    for state in (
        TaskState.QUEUED,
        TaskState.INSPECTING,
        TaskState.PLANNING,
        TaskState.EXECUTING,
        TaskState.VERIFYING,
    ):
        task.transition_to(state)
    return task


def test_completion_requires_unchanged_persisted_evidence(tmp_path):
    task = _verifying_task("persisted-evidence")
    task.record_verification(_successful_verification(task.task_id))
    with pytest.raises(WorkflowError, match="persisted"):
        task.transition_to(TaskState.COMPLETED, role="verifier")

    task.save(tmp_path / "task.json")
    task.verification_records[0].captured_output = "changed"
    with pytest.raises(WorkflowError, match="persisted"):
        task.transition_to(TaskState.COMPLETED, role="verifier")

    task.save(tmp_path / "task.json")
    task.transition_to(TaskState.COMPLETED, role="verifier")
    task.verification_records[0].captured_output = "changed after approval"
    with pytest.raises(WorkflowError, match="missing verifier approval"):
        task.to_dict()


def test_completion_digest_survives_integer_timestamps_after_reload(tmp_path):
    task = _verifying_task("integer-timestamps")
    task.record_verification(_successful_verification(
        task.task_id, started_at=100, ended_at=101, at=0,
    ))
    checkpoint = tmp_path / "task.json"
    task.save(checkpoint)
    task.transition_to(TaskState.COMPLETED, role="verifier")
    task.save(checkpoint)

    assert CodingTask.load(checkpoint).has_valid_completion


def test_registry_update_rejects_direct_state_changes(tmp_path):
    from mordecai.engineering.task_manager import TaskRegistry

    registry = TaskRegistry(checkpoint_dir=tmp_path)
    task = _verifying_task("direct-state")
    registry.add(task)
    with pytest.raises(WorkflowError, match="validated transition"):
        registry.update_task(task.task_id, status="completed")
    assert task.state == TaskState.VERIFYING


def test_completion_requires_successful_persisted_task_linked_execution_evidence(tmp_path):
    task = _verifying_task("evidence-task")
    with pytest.raises(WorkflowError, match="requires persisted successful"):
        task.transition_to(TaskState.COMPLETED, role="verifier")

    with pytest.raises(WorkflowError, match="task_id does not match"):
        task.record_verification(_successful_verification("another-task"))

    task.record_verification(_successful_verification("evidence-task", passed=False, exit_code=1))
    with pytest.raises(WorkflowError, match="requires persisted successful"):
        task.transition_to(TaskState.COMPLETED, role="verifier")

    task.verification_records = [
        _successful_verification("evidence-task", level=Level.COLLECTION),
    ]
    with pytest.raises(WorkflowError, match="requires persisted successful"):
        task.transition_to(TaskState.COMPLETED, role="verifier")

    task.verification_records = [
        _successful_verification("evidence-task", timeout_status=True),
    ]
    with pytest.raises(WorkflowError, match="requires persisted successful"):
        task.transition_to(TaskState.COMPLETED, role="verifier")

    task.verification_records = [
        _successful_verification("another-task"),
    ]
    with pytest.raises(WorkflowError, match="requires persisted successful"):
        task.transition_to(TaskState.COMPLETED, role="verifier")

    task.verification_records = [_successful_verification("evidence-task")]
    checkpoint = tmp_path / "task.json"
    task.save(checkpoint)
    restored = CodingTask.load(checkpoint)
    assert has_successful_task_verification(restored.task_id, restored.verification_records)
    assert restored.state == TaskState.PAUSED
    restored.resume()
    for state in (
        TaskState.INSPECTING,
        TaskState.PLANNING,
        TaskState.EXECUTING,
        TaskState.VERIFYING,
    ):
        restored.transition_to(state)
    assert restored.transition_to(TaskState.COMPLETED, role="verifier") == TaskState.COMPLETED


def test_legacy_completed_checkpoint_without_verification_is_blocked_and_persisted(tmp_path):
    from mordecai.engineering.task_manager import TaskRegistry

    standalone_checkpoint = tmp_path / "standalone-task.json"
    standalone_checkpoint.write_text(
        json.dumps({
            "task_id": "standalone-task",
            "goal": "old completion without evidence",
            "status": "completed",
            "state": "completed",
        }),
        encoding="utf-8",
    )
    standalone_task = CodingTask.load(standalone_checkpoint)
    assert standalone_task.state == TaskState.BLOCKED
    assert json.loads(standalone_checkpoint.read_text(encoding="utf-8"))["status"] == "blocked"

    checkpoint = tmp_path / "legacy-task.checkpoint.json"
    checkpoint.write_text(
        json.dumps({
            "checkpoint_version": 1,
            "task": {
                "task_id": "legacy-task",
                "goal": "old completion without evidence",
                "status": "completed",
                "state": "completed",
            },
            "events": [],
        }),
        encoding="utf-8",
    )

    registry = TaskRegistry(checkpoint_dir=tmp_path)
    task = registry.get_task("legacy-task")
    assert task is not None
    assert task.state == TaskState.BLOCKED
    assert task.status == TaskState.BLOCKED.value
    persisted = json.loads(checkpoint.read_text(encoding="utf-8"))
    assert persisted["task"]["state"] == TaskState.BLOCKED.value


def test_status_field_cannot_promote_canonical_state_without_transition():
    task = _verifying_task("status-tamper")
    task.status = TaskState.COMPLETED.value
    persisted = task.to_dict()
    assert persisted["state"] == TaskState.VERIFYING.value
    assert persisted["status"] == TaskState.VERIFYING.value


def test_direct_state_assignment_cannot_persist_completion_without_verifier_approval():
    task = _verifying_task("state-tamper")
    task.record_verification(_successful_verification("state-tamper"))
    task.state = TaskState.COMPLETED
    task.status = TaskState.COMPLETED.value
    with pytest.raises(WorkflowError, match="missing verifier approval"):
        task.to_dict()


def test_task_registry_completion_routes_require_verifier_and_persisted_evidence(tmp_path):
    from mordecai.engineering.task_manager import TaskRegistry

    registry = TaskRegistry(checkpoint_dir=tmp_path)
    task = _verifying_task("registry-completion")
    registry.add(task)

    with pytest.raises(WorkflowError, match="only the verifier may complete"):
        registry.set_status(task.task_id, "completed")
    with pytest.raises(WorkflowError, match="requires persisted successful"):
        registry.mark_completed(task.task_id)

    task.record_verification(_successful_verification(task.task_id))
    registry.update_task(task.task_id, task)
    registry.mark_completed(task.task_id)
    restored = TaskRegistry(checkpoint_dir=tmp_path).get_task(task.task_id)
    assert restored is not None
    assert restored.has_valid_completion


def test_legacy_task_status_migrates_and_interrupted_task_recovers_paused():
    task = CodingTask.from_dict({
        "task_id": "legacy-1",
        "goal": "resume legacy task",
        "status": "running",
    })
    assert task.state == TaskState.EXECUTING
    assert task.recover_interrupted() == TaskState.PAUSED
    payload = task.to_dict()
    assert payload["state"] == "paused"
    assert payload["status"] == "paused"


def test_process_death_recovery_preserves_completed_steps_and_pauses_in_progress(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    checkpoint_dir = tmp_path / "checkpoints"
    script = """
import os
import sys
from pathlib import Path
from mordecai.engineering.task_manager import TaskRegistry
from mordecai.engineering.workflow import CodingTask, Evidence, TaskState

registry = TaskRegistry(checkpoint_dir=Path(sys.argv[1]))
task = CodingTask(task_id="process-recovery", goal="survive process death")
task.add_step("inspect", "Inspect project", "repository_analyst")
task.add_step("implement", "Implement change", "developer")
registry.add(task)
for state in (TaskState.QUEUED, TaskState.INSPECTING, TaskState.PLANNING, TaskState.EXECUTING):
    task.transition_to(state)
registry.update_task(task.task_id, task)
task.attach_evidence("inspect", Evidence("manual_observation", "inspection complete"),
                     role="repository_analyst")
task.complete("inspect", role="repository_analyst")
task.steps[1].status = "in_progress"
task.steps[1].attempts = 1
registry.update_task(task.task_id, task)
os._exit(73)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(checkpoint_dir)],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parents[1],
        check=False,
    )
    assert result.returncode == 73, result.stderr

    from mordecai.engineering.task_manager import TaskRegistry

    restarted = TaskRegistry(checkpoint_dir=checkpoint_dir)
    task = restarted.get_task("process-recovery")
    assert task is not None
    assert task.state == TaskState.PAUSED
    assert task.paused_at is not None
    assert task.steps[0].status == "completed"
    assert task.steps[1].status == "in_progress"
    assert restarted.get_task_events(task.task_id)[-1]["result"] == (
        "interrupted task recovered as paused; explicit resume is required"
    )

    assert task.resume() == 1
    restarted.update_task(task.task_id, task)
    resumed = TaskRegistry(checkpoint_dir=checkpoint_dir).get_task(task.task_id)
    assert resumed is not None
    assert resumed.steps[0].status == "completed"
    assert resumed.steps[0].attempts == 0
    assert resumed.steps[1].status == "pending"
    assert resumed.steps[1].attempts == 1


def test_unfamiliar_python_project_completes_through_coding_and_verification(
    tmp_path, monkeypatch
):
    import asyncio
    import subprocess
    import sys
    from pathlib import Path

    from mordecai.engineering.agent_service import build_engineering_service
    from mordecai.engineering.routing import ToolChatResult, openai_compatible_profile
    from mordecai.engineering.sandbox import ExecutionPolicy
    from mordecai.engineering.verification import Level

    workspace = tmp_path / "unfamiliar-project"
    (workspace / "tests").mkdir(parents=True)
    state_dir = tmp_path / "runtime-state"
    policy = ExecutionPolicy(
        workspace=workspace,
        network_allowed=False,
        use_namespace_isolation=False,
    )
    profile = openai_compatible_profile(
        base_url="http://127.0.0.1:9/v1",
        model="scripted-acceptance",
        tool_calling=True,
    )
    child_script = """
import asyncio
import os
import sys
from pathlib import Path
from mordecai.engineering.agent_service import build_engineering_service
from mordecai.engineering.permissions import TaskPermissions
from mordecai.engineering.routing import ToolChatResult, openai_compatible_profile
from mordecai.engineering.sandbox import ExecutionPolicy
from mordecai.engineering.task_manager import TaskRegistry

workspace = Path(sys.argv[1])
state_dir = Path(sys.argv[2])
policy = ExecutionPolicy(workspace=workspace, network_allowed=False,
                         use_namespace_isolation=False)
profile = openai_compatible_profile(base_url="http://127.0.0.1:9/v1",
                                    model="scripted-acceptance", tool_calling=True)
def inspect_only(_profile, _messages, _tools, **_options):
    return ToolChatResult(content="repository inspected", tool_calls=[])

from mordecai.engineering import agent_loop
agent_loop.chat_completion_tools = inspect_only
original_update = TaskRegistry.update_task
def persist_then_exit(self, task_id, task=None, **kwargs):
    original_update(self, task_id, task, **kwargs)
    if task is not None and task.task_id == task_id and task.steps[0].status == "completed":
        os._exit(74)

TaskRegistry.update_task = persist_then_exit
service = build_engineering_service(workspace, state_dir, policy, profile=profile,
                                    allow_file_writes=True)
task_id = service.create_task(
    "Add an integer addition helper and a regression test",
    permissions=TaskPermissions(allow_file_writes=True),
)
print(task_id, flush=True)
asyncio.run(service.run_task(task_id))
"""
    child = subprocess.run(
        [sys.executable, "-c", child_script, str(workspace), str(state_dir)],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parents[1],
        check=False,
    )
    assert child.returncode == 74, child.stderr
    task_id = child.stdout.strip()

    service = build_engineering_service(
        workspace,
        state_dir,
        policy,
        profile=profile,
        allow_file_writes=True,
    )
    recovered_before_resume = service.get_task(task_id)
    assert recovered_before_resume.state == TaskState.PAUSED
    assert recovered_before_resume.steps[0].status == "completed"
    assert recovered_before_resume.steps[0].attempts == 1
    assert recovered_before_resume.steps[1].status == "pending"

    calls = []

    def scripted_completion(profile, messages, tools, **options):
        assert profile.model == "scripted-acceptance"
        assert tools
        assert options["timeout_s"] > 0
        prompt = next(message["content"] for message in messages if message["role"] == "user")
        calls.append(prompt)
        if "Perform the bounded implementation changes" in prompt:
            if any(message["role"] == "tool" for message in messages):
                return ToolChatResult(content="Implementation and regression test added", tool_calls=[])
            return ToolChatResult(
                content="",
                tool_calls=[
                    {
                        "id": "write-module",
                        "name": "write_file",
                        "arguments": {
                            "path": "calculator.py",
                            "content": "def add(left: int, right: int) -> int:\n    return left + right\n",
                        },
                    },
                    {
                        "id": "write-test",
                        "name": "write_file",
                        "arguments": {
                            "path": "tests/test_calculator.py",
                            "content": (
                                "from calculator import add\n\n"
                                "def test_adds_positive_and_negative_integers():\n"
                                "    assert add(7, -2) == 5\n"
                            ),
                        },
                    },
                ],
            )
        return ToolChatResult(content="Project inspection complete", tool_calls=[])

    monkeypatch.setattr(
        "mordecai.engineering.agent_loop.chat_completion_tools",
        scripted_completion,
    )
    result = asyncio.run(service.run_task(task_id))
    assert result["status"] == "completed"
    assert (workspace / "calculator.py").is_file()
    assert (workspace / "tests" / "test_calculator.py").is_file()
    assert len(calls) == 3
    assert not any("Inspect the repository and identify relevant files" in call for call in calls)
    assert sum("Perform the bounded implementation changes" in call for call in calls) == 2

    task = service.get_task(task_id)
    assert task.has_valid_completion
    assert all(step.status == "completed" for step in task.steps)
    assert all(step.attempts == 1 for step in task.steps)
    tool_events = [
        event for event in service.get_task_events(task_id)
        if event["tool"] == "write_file"
    ]
    assert len(tool_events) == 2
    assert all(event["specialist_identity"] for event in tool_events)
    assert any(
        record.level == Level.EXECUTION and record.passed and record.exit_code == 0
        for record in task.verification_records
    )
    assert {Level.SYNTAX, Level.EXECUTION}.issubset(
        {record.level for record in task.verification_records}
    )
    assert all(record.passed for record in task.verification_records)

    restarted = build_engineering_service(workspace, state_dir, policy)
    recovered = restarted.get_task(task_id)
    assert recovered.state == TaskState.COMPLETED
    assert recovered.has_valid_completion
    assert [
        event["specialist_identity"]
        for event in restarted.get_task_events(task_id)
        if event["tool"] == "write_file"
    ] == [event["specialist_identity"] for event in tool_events]


def test_duplicate_submission_is_persistent_and_cancelled_task_stays_cancelled(tmp_path):
    from mordecai.engineering.agent_service import build_engineering_service
    from mordecai.engineering.sandbox import ExecutionPolicy

    policy = ExecutionPolicy(workspace=tmp_path)
    service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    first = service.create_task("duplicate task", idempotency_key="submission-1")
    second = service.create_task("duplicate task", idempotency_key="submission-1")
    assert second == first

    restarted = build_engineering_service(tmp_path, tmp_path / "state", policy)
    third = restarted.create_task("duplicate task", idempotency_key="submission-1")
    assert third == first

    cancelled = restarted.cancel_task(first)
    assert cancelled["status"] == "cancelled"
    assert restarted.get_task(first).state.value == "cancelled"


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


def test_task_metadata_branch_title_progress_and_duration(tmp_path):
    from mordecai.engineering.agent_service import build_engineering_service
    from mordecai.engineering.sandbox import ExecutionPolicy
    from mordecai.engineering.workflow import generate_task_branch_name

    policy = ExecutionPolicy(workspace=tmp_path, network_allowed=False,
                             use_namespace_isolation=False)
    service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    task_id = service.create_task("Fix memory leak in parser",
                                  title="Resolve parser memory leak",
                                  max_duration_seconds=600,
                                  keep_alive=True,
                                  agent_session_id="session-1")
    task = service.get_task(task_id)

    assert task.title == "Resolve parser memory leak"
    assert task.branch_name.startswith("fix/memory-leak-")
    assert generate_task_branch_name(task_id, "Fix memory leak in parser", False).startswith("fix/")
    assert task.progress == 0
    assert task.max_duration_seconds == 600
    assert task.keep_alive is True
    assert task.agent_session_id == "session-1"
    assert task.set_progress(42, "context inspected") == 42

    path = tmp_path / "task.json"
    task.save(path)
    loaded = type(task).load(path)
    assert loaded.progress == 42
    assert loaded.keep_alive is True
    assert loaded.branch_name == task.branch_name


def test_task_duration_bounds_are_enforced(tmp_path):
    from mordecai.engineering.agent_service import build_engineering_service
    from mordecai.engineering.sandbox import ExecutionPolicy
    from mordecai.engineering.workflow import WorkflowError

    policy = ExecutionPolicy(workspace=tmp_path, network_allowed=False,
                             use_namespace_isolation=False)
    service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    with __import__("pytest").raises(WorkflowError, match="max_duration_seconds"):
        service.create_task("short task", max_duration_seconds=29)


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


def test_verify_task_requires_real_passing_pytest(tmp_path):
    from mordecai.engineering.agent_service import build_engineering_service
    from mordecai.engineering.verification import Level
    from mordecai.engineering.workflow import TaskState

    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert 1 == 1\n", encoding="utf-8")
    from mordecai.engineering.sandbox import ExecutionPolicy

    policy = ExecutionPolicy(workspace=tmp_path, network_allowed=False,
                             use_namespace_isolation=False)
    service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    task_id = service.create_task("verify passing behavior")
    assert service.verify_task(task_id) is True
    verified_task = service.get_task(task_id)
    assert verified_task.state == TaskState.VERIFYING
    assert {record.level for record in verified_task.verification_records} == {
        Level.SYNTAX,
        Level.EXECUTION,
    }
    assert has_successful_task_verification(task_id, verified_task.verification_records)

    restarted_service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    restarted_task = restarted_service.get_task(task_id)
    assert restarted_task is not None
    assert has_successful_task_verification(task_id, restarted_task.verification_records)

    (tmp_path / "tests" / "test_fail.py").write_text("def test_fail():\n    assert False\n", encoding="utf-8")
    assert service.verify_task(task_id) is False
    assert not has_successful_task_verification(task_id, verified_task.verification_records)


def test_full_repair_cycle_reaches_commit_gate():
    task = _task()
    _drive(task, "diff_review")
    gate = task.commit_gate()
    assert gate["allowed"] is True and gate["verified"] == len(REPAIR_CYCLE)


def test_commit_gate_blocks_incomplete():
    task = _task()
    assert task.commit_gate()["allowed"] is False


def test_corrupt_checkpoint_is_reported_at_registry_startup(tmp_path):
    from mordecai.engineering.task_manager import TaskRegistry

    checkpoint = tmp_path / "bad-task.checkpoint.json"
    checkpoint.write_text("{not json", encoding="utf-8")
    registry = TaskRegistry(checkpoint_dir=tmp_path)

    records = registry.corruption_records()
    assert len(records) == 1
    assert records[0]["task_id"] == "bad-task"
    assert "JSONDecodeError" in records[0]["reason"]
    assert registry.get_task("bad-task") is None
    assert (tmp_path / "bad-task.checkpoint.json.corrupt").exists()


def test_task_absolute_deadline_survives_restart(tmp_path):
    task = CodingTask(task_id="deadline-task", goal="bounded work", started_at=100.0,
                      deadline_at=400.0, max_duration_seconds=300)
    path = tmp_path / "deadline.json"
    task.save(path)
    loaded = CodingTask.load(path)
    assert loaded.started_at == 100.0
    assert loaded.deadline_at == 400.0


def test_corruption_health_survives_registry_restart(tmp_path):
    from mordecai.engineering.task_manager import TaskRegistry

    (tmp_path / "bad.checkpoint.json").write_text("{bad", encoding="utf-8")
    first = TaskRegistry(checkpoint_dir=tmp_path)
    assert len(first.corruption_records()) == 1

    restarted = TaskRegistry(checkpoint_dir=tmp_path)
    records = restarted.corruption_records()
    assert len(records) == 1
    assert records[0]["task_id"] == "bad"
    assert records[0]["recovery_status"] == "quarantined"


def test_task_persistence_roundtrip_survives_restart(tmp_path):
    task = _task()
    task.attach_evidence("repair-reproduce", Evidence("reproduction", "crash reproduced"), role="debugger")
    task.complete("repair-reproduce", role="debugger")
    task.verify("repair-reproduce", verifier_role="verifier", evidence_summary="re-ran repro")
    path = tmp_path / "task.json"
    task.save(path)

    loaded = CodingTask.load(path)
    assert loaded.task_id == task.task_id
    by_id = {s.step_id: s for s in loaded.steps}
    # Completed/verified work is checkpointed: a resumed run must not redo it.
    assert by_id["repair-reproduce"].status == "verified"
    assert by_id["repair-reproduce"].evidence[0].kind == "reproduction"
    assert loaded.next_pending().step_id == "repair-root_cause"


def test_task_fork_preserves_completed_evidence_and_resets_running():
    task = _task()
    task.attach_evidence("repair-reproduce", Evidence("reproduction", "crash reproduced"), role="debugger")
    task.complete("repair-reproduce", role="debugger")
    task.verify("repair-reproduce", verifier_role="verifier", evidence_summary="reproduced independently")
    forked = task.fork("forked-task", goal="investigate variant")

    assert forked.task_id == "forked-task"
    assert forked.goal == "investigate variant"
    assert forked.status == "created"
    reproduce = next(step for step in forked.steps if step.step_id == "repair-reproduce")
    assert reproduce.status == "verified"
    assert reproduce.evidence[0].kind == "reproduction"
    assert forked.verification_records == []


def test_cancel_blocks_mutation_and_bounds_retries():
    task = _task()
    task.block("repair-fix", role="developer", reason="tests failing")
    task.cancel(role="operator", reason="superseded by newer task")
    with pytest.raises(WorkflowError):
        task.complete("repair-fix", role="developer")
    assert task.resume() == 0  # nothing was in_progress
    for _ in range(3):
        task.retry("repair-fix", role="operator")
        task.block("repair-fix", role="developer", reason="still failing")
    with pytest.raises(WorkflowError, match="attempt budget"):
        task.retry("repair-fix", role="operator")


def test_corrupt_checkpoint_is_a_clear_error(tmp_path):
    path = tmp_path / "task.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(WorkflowError, match="corrupt"):
        CodingTask.load(path)


# -- agent tool-calling loop ---------------------------------------------------
def _scripted_transport(script):
    """Fake OpenAI-compatible transport replaying a list of payloads."""
    import json as _json
    state = {"i": 0, "bodies": []}

    def send(method, url, headers, body, timeout_s):
        state["bodies"].append(_json.loads(body.decode()) if body else {})
        payload = script[min(state["i"], len(script) - 1)]
        state["i"] += 1
        return 200, _json.dumps(payload).encode()

    return send, state


def _tool_call(call_id, name, arguments):
    import json as _json
    return {"choices": [{"message": {"content": None, "tool_calls": [
        {"id": call_id, "type": "function",
         "function": {"name": name, "arguments": _json.dumps(arguments)}}]}}]}


def test_agent_loop_reads_writes_and_runs(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.routing import openai_compatible_profile as ocp

    (tmp_path / "note.txt").write_text("hello agent", encoding="utf-8")
    script = [
        _tool_call("c1", "read_file", {"path": "note.txt"}),
        _tool_call("c2", "write_file", {"path": "out.txt", "content": "written"}),
        _tool_call("c3", "run_command",
                   {"argv": ["python3", "-c", "print('ran')"]}),
        {"choices": [{"message": {"content": "done: read, wrote, ran"}}]},
    ]
    send, state = _scripted_transport(script)
    from mordecai.engineering.permissions import TaskPermissions
    loop = CodingAgentLoop(
        tmp_path,
        allow_file_writes=True,
        permissions=TaskPermissions(allow_file_writes=True, allow_commands=True),
    )
    result = loop.run(
        ocp(base_url="http://127.0.0.1:9/v1", model="m"),
        [{"role": "user", "content": "inspect, write, run"}],
        transport=send, max_steps=6)
    assert result.finished is True and result.content.startswith("done")
    assert (tmp_path / "out.txt").read_text(encoding="utf-8") == "written"
    assert [t["tool"] for t in result.tool_log] == ["read_file", "write_file", "run_command"]
    assert all(t["ok"] for t in result.tool_log)
    # Tools were actually offered to the model, and results fed back as tool msgs.
    assert state["bodies"][0].get("tools")
    tool_msgs = [m for m in result.messages if m.get("role") == "tool"]
    assert len(tool_msgs) == 3 and "ran" in tool_msgs[2]["content"]


def test_agent_loop_write_disabled_and_escape_refused(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.routing import openai_compatible_profile as ocp

    script = [
        _tool_call("c1", "write_file", {"path": "x.txt", "content": "nope"}),
        _tool_call("c2", "read_file", {"path": "../outside.txt"}),
        {"choices": [{"message": {"content": "understood limits"}}]},
    ]
    send, _state = _scripted_transport(script)
    loop = CodingAgentLoop(tmp_path)  # writes disabled by default
    result = loop.run(ocp(base_url="http://127.0.0.1:9/v1", model="m"),
                      [{"role": "user", "content": "go"}], transport=send)
    assert result.finished is True
    assert [t["ok"] for t in result.tool_log] == [False, False]
    assert not (tmp_path / "x.txt").exists()


def test_agent_loop_get_diff_and_rollback(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.routing import openai_compatible_profile as ocp

    (tmp_path / "kept.txt").write_text("before\n", encoding="utf-8")
    script = [
        _tool_call("c1", "write_file", {"path": "kept.txt", "content": "after\n"}),
        _tool_call("c2", "get_diff", {"path": "kept.txt"}),
        _tool_call("c3", "rollback_file", {"path": "kept.txt"}),
        {"choices": [{"message": {"content": "rolled back"}}]},
    ]
    send, _state = _scripted_transport(script)
    loop = CodingAgentLoop(tmp_path, allow_file_writes=True)
    result = loop.run(
        ocp(base_url="http://127.0.0.1:9/v1", model="m"),
        [{"role": "user", "content": "change and revert"}],
        transport=send,
        max_steps=4,
    )

    assert result.finished is True
    assert [t["tool"] for t in result.tool_log] == ["write_file", "get_diff", "rollback_file"]
    assert (tmp_path / "kept.txt").read_text(encoding="utf-8") == "before\n"
    diff_messages = [m for m in result.messages if m.get("role") == "tool"]
    assert "-before" in diff_messages[1]["content"]
    assert "+after" in diff_messages[1]["content"]


def test_agent_loop_diff_rechecks_snapshot_target(tmp_path, monkeypatch):
    from pathlib import Path

    from mordecai.engineering.agent_loop import CodingAgentLoop

    root = tmp_path / "workspace"
    root.mkdir()
    source = root / "note.txt"
    source.write_text("before\n", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("private\n", encoding="utf-8")
    loop = CodingAgentLoop(root, allow_file_writes=True)
    ok, _ = loop.execute_tool("write_file", {"path": "note.txt", "content": "after\n"})
    assert ok
    original_resolve = Path.resolve

    def resolve(path, *args, **kwargs):
        if path == source:
            return outside
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)
    ok, result = loop.execute_tool("get_diff", {"path": "note.txt"})
    assert ok is False
    assert "escapes workspace" in result["error"]


def test_agent_loop_diff_rejects_redirected_in_workspace_target(tmp_path, monkeypatch):
    from pathlib import Path

    from mordecai.engineering.agent_loop import CodingAgentLoop

    source = tmp_path / "note.txt"
    source.write_text("before\n", encoding="utf-8")
    other = tmp_path / "other.txt"
    other.write_text("unrelated\n", encoding="utf-8")
    loop = CodingAgentLoop(tmp_path, allow_file_writes=True)
    ok, _ = loop.execute_tool("write_file", {"path": "note.txt", "content": "after\n"})
    assert ok
    original_resolve = Path.resolve

    def resolve(path, *args, **kwargs):
        if path == source:
            return other
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)
    ok, result = loop.execute_tool("get_diff", {"path": "note.txt"})
    assert ok is False
    assert "target changed" in result["error"]


def test_agent_loop_diff_rejects_replaced_symlink(tmp_path):
    import pytest

    from mordecai.engineering.agent_loop import CodingAgentLoop

    root = tmp_path / "workspace"
    root.mkdir()
    source = root / "note.txt"
    source.write_text("before\n", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("private\n", encoding="utf-8")
    loop = CodingAgentLoop(root, allow_file_writes=True)
    ok, _ = loop.execute_tool("write_file", {"path": "note.txt", "content": "after\n"})
    assert ok
    source.unlink()
    try:
        source.symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"file symlinks unavailable: {exc}")

    ok, result = loop.execute_tool("get_diff", {"path": "note.txt"})
    assert ok is False
    assert "escapes workspace" in result["error"]


def test_engineering_service_rolls_back_durable_task_snapshot(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.agent_service import build_engineering_service
    from mordecai.engineering.sandbox import ExecutionPolicy

    (tmp_path / "text.txt").write_text("before", encoding="utf-8")
    policy = ExecutionPolicy(workspace=tmp_path, network_allowed=False,
                             use_namespace_isolation=False)
    service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    task_id = service.create_task("change text")
    snapshot_dir = tmp_path / ".mordecai" / "engineering-snapshots" / task_id
    loop = CodingAgentLoop(tmp_path, allow_file_writes=True, snapshots_dir=snapshot_dir)
    ok, _payload = loop.execute_tool("write_file", {"path": "text.txt", "content": "after"})
    assert ok

    restarted = build_engineering_service(tmp_path, tmp_path / "state", policy)
    result = restarted.rollback_file(task_id, "text.txt")
    assert result["rolled_back"] is True
    assert (tmp_path / "text.txt").read_text(encoding="utf-8") == "before"


def test_agent_loop_enforces_specialist_allowed_tools(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    verifier = CodingAgentLoop(tmp_path, allowed_tools=("read_file", "search_files", "run_command", "get_diff"))
    ok, payload = verifier.execute_tool("write_file", {"path": "x.txt", "content": "no"})
    assert ok is False
    assert "not allowed for this specialist role" in payload["error"]

    developer = CodingAgentLoop(tmp_path, allow_file_writes=True,
                                allowed_tools=("read_file", "write_file", "run_command", "get_diff"))
    ok, payload = developer.execute_tool("write_file", {"path": "x.txt", "content": "yes"})
    assert ok is True


def test_agent_loop_only_advertises_supported_specialist_tools(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.routing import openai_compatible_profile as ocp
    from mordecai.engineering.tool_registry import specialist_tools

    send, state = _scripted_transport([{"choices": [{"message": {"content": "done"}}]}])
    allowed_tools = specialist_tools("verifier")
    loop = CodingAgentLoop(tmp_path, allowed_tools=allowed_tools)
    result = loop.run(
        ocp(base_url="http://127.0.0.1:9/v1", model="m"),
        [{"role": "user", "content": "verify changes"}],
        transport=send,
    )

    advertised = {
        tool["function"]["name"]
        for tool in state["bodies"][0]["tools"]
    }
    assert result.finished is True
    assert "read_file" in advertised
    assert "read_multiple_files" in advertised
    assert "get_file_metadata" in advertised
    assert "write_file" not in advertised
    assert "run_tests" not in advertised
    assert "run_command" not in advertised
    assert advertised.issubset(set(allowed_tools))


def test_agent_loop_durable_snapshot_and_binary_rejection(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    snapshot_dir = tmp_path / ".mordecai" / "snapshots" / "task-1"
    (tmp_path / "text.txt").write_text("before", encoding="utf-8")
    first = CodingAgentLoop(tmp_path, allow_file_writes=True, snapshots_dir=snapshot_dir)
    ok, payload = first.execute_tool("write_file", {"path": "text.txt", "content": "after"})
    assert ok and payload["bytes_written"] == 5

    restarted = CodingAgentLoop(tmp_path, allow_file_writes=True, snapshots_dir=snapshot_dir)
    ok, payload = restarted.execute_tool("rollback_file", {"path": "text.txt"})
    assert ok and payload["rolled_back"] is True
    assert (tmp_path / "text.txt").read_text(encoding="utf-8") == "before"

    (tmp_path / "binary.bin").write_bytes(b"\x00\xff")
    ok, payload = restarted.execute_tool("write_file", {"path": "binary.bin", "content": "replacement"})
    assert ok is False
    assert "binary file" in payload["error"]


def test_agent_loop_step_budget_exhaustion_is_honest(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.routing import openai_compatible_profile as ocp

    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    send, _state = _scripted_transport([_tool_call("c", "read_file", {"path": "a.txt"})])
    loop = CodingAgentLoop(tmp_path)
    result = loop.run(ocp(base_url="http://127.0.0.1:9/v1", model="m"),
                      [{"role": "user", "content": "loop forever"}],
                      transport=send, max_steps=2)
    assert result.finished is False and result.steps == 2
    assert len(result.tool_log) == 2


# -- live provider execution -------------------------------------------------
def _json_transport(status, payload):
    import json as _json
    def send(method, url, headers, body, timeout_s):
        return status, _json.dumps(payload).encode()
    return send


def test_probe_and_chat_via_fake_transport():
    profile = openai_compatible_profile(base_url="http://127.0.0.1:9/v1", model="m1")
    health = probe_provider(profile, transport=_json_transport(200, {"data": [{"id": "m1"}]}))
    assert health.status == "healthy" and "models=1" in health.detail

    content = chat_completion(
        profile, [{"role": "user", "content": "hi"}],
        transport=_json_transport(200, {"choices": [{"message": {"content": "hello"}}]}))
    assert content == "hello"

    denied = probe_provider(profile, transport=_json_transport(401, {}))
    assert denied.status == "unhealthy" and "auth" in denied.detail


def test_direct_ollama_transport_bounds_response(monkeypatch):
    import urllib.request

    from mordecai.engineering.routing import _direct_transport

    class OversizedResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self, size):
            return b"x" * size

    class Opener:
        def open(self, request, timeout):
            return OversizedResponse()

    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: Opener())
    with pytest.raises(ProviderExecutionError, match="response-too-large"):
        _direct_transport("GET", "http://127.0.0.1:11434/api/tags", {}, None, 1)


def test_discover_models_returns_only_measured_catalog():
    from mordecai.engineering.routing import discover_provider_models

    openai = openai_compatible_profile(base_url="http://127.0.0.1:9/v1", model="m1")
    models = discover_provider_models(openai, transport=_json_transport(200, {"data": [{"id": "m1"}, {"id": "m2"}]}))
    assert models["status"] == "measured"
    assert models["models"] == ["m1", "m2"]

    ollama = ollama_profile(base_url="http://127.0.0.1:9", model="qwen")
    models = discover_provider_models(ollama, transport=_json_transport(200, {"models": [{"name": "qwen:7b"}]}))
    assert models["status"] == "measured"
    assert models["models"] == ["qwen:7b"]

    remote_ollama = ollama_profile(base_url="http://192.168.1.20:11434", model="qwen")
    refused = discover_provider_models(remote_ollama, transport=_json_transport(200, {"models": []}))
    assert refused["status"] == "blocked"
    assert "local-endpoint-refused" in refused["detail"]
    invalid_port = discover_provider_models(
        ollama_profile(base_url="http://127.0.0.1:not-a-port", model="qwen"),
        transport=_json_transport(200, {"models": []}),
    )
    assert invalid_port["status"] == "blocked"
    assert "invalid-endpoint" in invalid_port["detail"]


def test_custom_provider_headers_are_sent_without_logging_values():
    profile = openai_compatible_profile(
        name="custom",
        base_url="http://127.0.0.1:9/v1",
        model="m",
    )
    profile = ProviderProfile(
        name=profile.name,
        kind=profile.kind,
        base_url=profile.base_url,
        model=profile.model,
        local=profile.local,
        paid=profile.paid,
        offline_capable=profile.offline_capable,
        streaming=profile.streaming,
        vision=profile.vision,
        tool_calling=profile.tool_calling,
        max_context=profile.max_context,
        cost_tier=profile.cost_tier,
        notes=profile.notes,
        custom_headers={"X-Tenant": "mordecai"},
    )

    seen = {}
    def send(method, url, headers, body, timeout_s):
        seen.update(headers)
        return 200, b'{"choices":[{"message":{"content":"ok"}}]}'

    assert chat_completion(profile, [], transport=send) == "ok"
    assert seen["X-Tenant"] == "mordecai"


def test_chat_retries_transient_but_not_4xx_and_never_paid_silently():
    profile = ollama_profile(base_url="http://127.0.0.1:9", model="m")
    calls = {"n": 0}

    def flaky(method, url, headers, body, timeout_s):
        calls["n"] += 1
        if calls["n"] < 3:
            return 500, b"{}"
        import json as _json
        return 200, _json.dumps({"message": {"content": "ok"}}).encode()

    assert chat_completion(profile, [], transport=flaky, sleep=lambda s: None) == "ok"
    assert calls["n"] == 3

    with pytest.raises(ProviderExecutionError) as exc:
        chat_completion(profile, [], transport=_json_transport(404, {}), sleep=lambda s: None)
    assert exc.value.classification.startswith("endpoint-not-found")

    paid = hosted_profile("paid", "m")
    with pytest.raises(ProviderExecutionError) as exc2:
        chat_completion(paid, [], transport=_json_transport(200, {}))
    assert exc2.value.classification == "paid-not-allowed"


def test_execute_with_fallback_skips_broken_and_reports():
    bad = openai_compatible_profile(name="bad", base_url="http://127.0.0.1:9/v1", model="m")
    good = openai_compatible_profile(name="good", base_url="http://127.0.0.1:9/v1", model="m")

    def send(method, url, headers, body, timeout_s):
        import json as _json
        if "bad" in url or method == "GET":
            return 500, b"{}"
        return 200, _json.dumps({"choices": [{"message": {"content": "from-good"}}]}).encode()

    # Inject distinct base URLs per profile via transport URL inspection.
    def routed(method, url, headers, body, timeout_s):
        if ":bad" in url or "badhost" in url:
            return 500, b"{}"
        return send(method, url, headers, body, timeout_s)

    bad = openai_compatible_profile(name="bad", base_url="http://badhost:9/v1", model="m")
    good = openai_compatible_profile(name="good", base_url="http://127.0.0.1:9/v1", model="m")
    router = ModelRouter([bad, good])
    name, content, failures = router.execute_with_fallback(
        RoutingRequirements(), messages=[{"role": "user", "content": "x"}],
        transport=routed, max_retries=0)
    assert name == "good" and content == "from-good"
    assert failures and failures[0]["provider"] == "bad"


def test_live_localhost_http_roundtrip():
    """Real socket round-trip against a stub OpenAI-compatible server."""
    import json as _json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # silence test server
            pass

        def _reply(self, payload):
            body = _json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._reply({"data": [{"id": "stub-model"}]})

        def do_POST(self):
            self._reply({"choices": [{"message": {"content": "live-hello"}}]})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}/v1"
        profile = openai_compatible_profile(base_url=base, model="stub-model")
        health = probe_provider(profile, timeout_s=5.0)
        assert health.status == "healthy"
        content = chat_completion(profile, [{"role": "user", "content": "hi"}], timeout_s=5.0)
        assert content == "live-hello"
    finally:
        server.shutdown()
