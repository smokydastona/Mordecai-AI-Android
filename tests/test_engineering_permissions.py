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
        assert descriptor.output_schema["properties"]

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


def test_read_only_specialist_tools_are_confined_and_registry_backed(tmp_path):
    from mordecai.engineering.agent_loop import (
        CodingAgentLoop,
        available_coding_tool_ids,
    )
    from mordecai.engineering.tool_registry import default_tool_registry

    source_dir = tmp_path / "src"
    source_dir.mkdir()
    source = source_dir / "sample.py"
    source.write_text("def target_function():\n    return 42\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'sample'\n", encoding="utf-8")
    (tmp_path / "package.json").mkdir()

    loop = CodingAgentLoop(tmp_path)
    expected_tools = {
        "repository_tree",
        "repository_context",
        "documentation_search",
        "read_multiple_files",
        "find_references",
        "get_file_metadata",
        "detect_project_type",
        "get_execution_capabilities",
    }
    registry = default_tool_registry()
    for tool_id in expected_tools:
        assert tool_id in available_coding_tool_ids()
        descriptor = registry.get(tool_id)
        assert descriptor is not None
        assert descriptor.permission_scope == "READ"
        assert descriptor.requires_operator_approval is False
        assert descriptor.output_schema["properties"]
        assert tool_id not in available_coding_tool_ids(
            permissions=TaskPermissions(allow_file_reads=False),
        )

    tree_ok, tree = loop.execute_tool("repository_tree", {"path": "src"})
    assert tree_ok is True
    assert tree["files"] == ["src/sample.py"]

    read_ok, read = loop.execute_tool(
        "read_multiple_files",
        {"paths": ["src/sample.py", "pyproject.toml"]},
    )
    assert read_ok is True
    assert [entry["path"] for entry in read["files"]] == ["src/sample.py", "pyproject.toml"]
    assert "target_function" in read["files"][0]["text"]

    references_ok, references = loop.execute_tool(
        "find_references",
        {"name": "target_function"},
    )
    assert references_ok is True
    assert any(hit["file"] == "src/sample.py" for hit in references["references"])

    literal_ok, literal_references = loop.execute_tool(
        "find_references",
        {"name": "target_function("},
    )
    assert literal_ok is True
    assert any(hit["file"] == "src/sample.py" for hit in literal_references["references"])
    regex_like_ok, regex_like_references = loop.execute_tool(
        "find_references",
        {"name": "target.*function"},
    )
    assert regex_like_ok is True
    assert regex_like_references["references"] == []

    metadata_ok, metadata = loop.execute_tool(
        "get_file_metadata",
        {"path": "src/sample.py"},
    )
    assert metadata_ok is True
    assert metadata["size_bytes"] == source.stat().st_size
    assert metadata["extension"] == ".py"

    project_ok, project = loop.execute_tool("detect_project_type", {})
    assert project_ok is True
    assert "python" in project["project_types"]
    assert "javascript" not in project["project_types"]
    assert "pyproject.toml" in project["manifests"]

    capabilities_ok, capabilities = loop.execute_tool("get_execution_capabilities", {})
    assert capabilities_ok is True
    assert "strong_isolation_available" in capabilities


def test_repository_context_and_documentation_search_are_bounded_reads(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    source_dir = tmp_path / "src"
    docs_dir = tmp_path / "docs"
    source_dir.mkdir()
    docs_dir.mkdir()
    (source_dir / "engine.py").write_text(
        "class Engine:\n    def run(self):\n        return 'ready'\n",
        encoding="utf-8",
    )
    (docs_dir / "guide.md").write_text(
        "Runtime policy is strict (and explicit).\n",
        encoding="utf-8",
    )
    (docs_dir / "bulk.md").write_text(
        "".join(f"match line {line}\n" for line in range(25)),
        encoding="utf-8",
    )
    loop = CodingAgentLoop(tmp_path)

    context_ok, context = loop.execute_tool(
        "repository_context",
        {"query": "Engine run", "budget_chars": 2_000},
    )
    assert context_ok is True
    assert context["context"]
    assert "class Engine" in context["context"][0]["text"]
    assert sum(item["chars"] for item in context["context"]) <= 2_000

    docs_ok, docs = loop.execute_tool(
        "documentation_search",
        {"query": "strict (and explicit)"},
    )
    assert docs_ok is True
    assert docs["results"] == [{
        "file": "docs/guide.md",
        "line": 1,
        "text": "Runtime policy is strict (and explicit).",
    }]
    assert docs["files_scanned"] == 2
    assert docs["truncated"] is False

    literal_ok, literal = loop.execute_tool(
        "documentation_search",
        {"query": "strict.*explicit"},
    )
    assert literal_ok is True
    assert literal["results"] == []

    bounded_ok, bounded = loop.execute_tool(
        "documentation_search",
        {"query": "match"},
    )
    assert bounded_ok is True
    assert len(bounded["results"]) == 20
    assert bounded["truncated"] is True

    oversized_query_ok, oversized_query = loop.execute_tool(
        "documentation_search",
        {"query": "x" * 201},
    )
    assert oversized_query_ok is False
    assert "exceeds 200 characters" in oversized_query["error"]

    invalid_budget_ok, invalid_budget = loop.execute_tool(
        "repository_context",
        {"query": "Engine", "budget_chars": 50_000},
    )
    assert invalid_budget_ok is False
    assert "between 1,000 and 12,000" in invalid_budget["error"]

    (docs_dir / "large.md").write_text(
        "x" * 64_001 + "\noutside-window\n",
        encoding="utf-8",
    )
    bounded_loop = CodingAgentLoop(tmp_path)
    large_file_ok, large_file = bounded_loop.execute_tool(
        "documentation_search",
        {"query": "outside-window"},
    )
    assert large_file_ok is True
    assert large_file["results"] == []
    assert large_file["truncated"] is True


def test_read_multiple_files_bounds_input_and_content(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    (tmp_path / "large.txt").write_text("x" * 5_000, encoding="utf-8")
    loop = CodingAgentLoop(tmp_path)

    ok, result = loop.execute_tool(
        "read_multiple_files",
        {"paths": ["large.txt"]},
    )
    assert ok is True
    assert len(result["files"][0]["text"]) == 4_000
    assert result["files"][0]["truncated"] is True

    too_many_ok, too_many = loop.execute_tool(
        "read_multiple_files",
        {"paths": [f"{index}.txt" for index in range(6)]},
    )
    assert too_many_ok is False
    assert "at most 5" in too_many["error"]

    escape_ok, escape = loop.execute_tool(
        "read_multiple_files",
        {"paths": ["../outside.txt"]},
    )
    assert escape_ok is False
    assert "escapes workspace" in escape["error"]
