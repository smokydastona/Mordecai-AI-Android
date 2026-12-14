from mordecai.engineering.permissions import (
    GlobalPermissions,
    TaskPermissions,
    effective_permissions,
)
from mordecai.engineering.workflow import CodingTask


def test_effective_permissions_intersect_global_and_task_grants():
    global_limits = GlobalPermissions(allow_file_writes=False, allow_commands=False)
    task = TaskPermissions(allow_file_writes=True, allow_commands=True)

    effective = effective_permissions(global_limits, task)

    assert effective.allow_file_writes is False
    assert effective.allow_commands is False


def test_task_permissions_persist_across_checkpoint_round_trip():
    task = CodingTask(
        task_id="permission-task",
        goal="apply an authorized change",
        permissions=TaskPermissions(
            allow_file_writes=True,
            allow_commands=True,
            allow_paid_models=True,
        ),
    )

    restored = CodingTask.from_dict(task.to_dict())

    assert restored.permissions.allow_file_writes is True
    assert restored.permissions.allow_commands is True
    assert restored.permissions.allow_paid_models is True


def test_coding_loop_denies_write_and_command_without_task_permissions(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    loop = CodingAgentLoop(tmp_path)

    write_ok, write = loop.execute_tool("write_file", {"path": "blocked.txt", "content": "no"})
    command_ok, command = loop.execute_tool("run_command", {"argv": ["python", "-c", "print('no')"]})

    assert write_ok is False
    assert command_ok is False
    assert "allow_file_writes=False" in str(write["error"])
    assert "allow_commands=False" in str(command["error"])
    assert not (tmp_path / "blocked.txt").exists()
