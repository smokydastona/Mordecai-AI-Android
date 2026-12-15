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


def test_coding_loop_supports_list_create_delete_and_find_symbol(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    (tmp_path / "sample.py").write_text("def find_me():\n    return 1\n", encoding="utf-8")
    loop = CodingAgentLoop(
        tmp_path,
        allow_file_writes=True,
        permissions=TaskPermissions(allow_file_reads=True, allow_file_writes=True),
    )

    listed_ok, listed = loop.execute_tool("list_files", {})
    assert listed_ok is True
    assert "sample.py" in listed["files"]

    created_ok, created = loop.execute_tool(
        "create_file",
        {"path": "created.txt", "content": "created"},
    )
    assert created_ok is True
    assert (tmp_path / "created.txt").read_text(encoding="utf-8") == "created"

    deleted_ok, deleted = loop.execute_tool("delete_file", {"path": "created.txt"})
    assert deleted_ok is True
    assert deleted["deleted"] is True
    assert not (tmp_path / "created.txt").exists()

    found_ok, found = loop.execute_tool("find_symbol", {"name": "find_me"})
    assert found_ok is True
    assert any(symbol["name"] == "find_me" for symbol in found["symbols"])


def test_default_registry_contains_new_loop_tools_and_specialist_sets():
    from mordecai.engineering.tool_registry import (
        authorize_tool,
        default_tool_registry,
        specialist_tools,
    )
    from mordecai.engineering.permissions import TaskPermissions

    registry = default_tool_registry()
    for tool_id in ("list_files", "create_file", "delete_file", "find_symbol"):
        assert registry.get(tool_id) is not None
    assert "write_file" not in specialist_tools("verifier")
    assert "create_file" not in specialist_tools("verifier")

    try:
        authorize_tool("list_files", TaskPermissions(allow_file_reads=False))
    except PermissionError:
        pass
    else:
        raise AssertionError("read-disabled permissions allowed list_files")

    try:
        authorize_tool("create_file", TaskPermissions(allow_file_writes=False))
    except PermissionError:
        pass
    else:
        raise AssertionError("write-disabled permissions allowed create_file")


def test_agent_loop_provider_schemas_are_registry_derived():
    from mordecai.engineering.agent_loop import (
        CODING_TOOLS,
        available_coding_tool_ids,
    )
    from mordecai.engineering.tool_registry import default_tool_registry

    registry = default_tool_registry()
    tool_ids = [tool["function"]["name"] for tool in CODING_TOOLS]
    assert len(tool_ids) == len(set(tool_ids))
    assert tuple(tool_ids) == available_coding_tool_ids()
    for tool in CODING_TOOLS:
        descriptor = registry.get(tool["function"]["name"])
        assert descriptor is not None
        assert tool["function"]["parameters"] == descriptor.input_schema

    assert registry.get("write_file").input_schema["required"] == ["path", "content"]
    assert registry.get("run_command").input_schema["required"] == ["argv"]


def test_specialist_tool_identity_excludes_unimplemented_loop_tools():
    from mordecai.engineering.agent_loop import available_coding_tool_ids
    from mordecai.engineering.tool_registry import specialist_tools

    verifier_tools = available_coding_tool_ids(specialist_tools("verifier"))
    assert "read_file" in verifier_tools
    assert "write_file" not in verifier_tools
    assert "run_tests" not in verifier_tools

    granted_developer_tools = available_coding_tool_ids(
        specialist_tools("developer"),
        TaskPermissions(allow_file_writes=True, allow_commands=True),
    )
    assert "write_file" in granted_developer_tools
    assert "run_command" in granted_developer_tools
