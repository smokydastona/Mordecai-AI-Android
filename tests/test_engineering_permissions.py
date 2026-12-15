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


def test_read_file_bounds_input_and_reports_truncation(tmp_path, monkeypatch):
    from pathlib import Path

    from mordecai.engineering.agent_loop import CodingAgentLoop, MAX_READ_CHARS

    source = tmp_path / "large.txt"
    source.write_bytes(b"\xff" * (MAX_READ_CHARS * 4 + 10))
    loop = CodingAgentLoop(tmp_path)
    original_open = Path.open
    reads = []

    class TrackedStream:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            self.stream.__enter__()
            return self

        def __exit__(self, *args):
            return self.stream.__exit__(*args)

        def read(self, size=-1):
            reads.append(size)
            return self.stream.read(size)

    def open_file(path, *args, **kwargs):
        stream = original_open(path, *args, **kwargs)
        if path == source and args and args[0] == "rb":
            return TrackedStream(stream)
        return stream

    monkeypatch.setattr(Path, "open", open_file)
    ok, result = loop.execute_tool("read_file", {"path": "large.txt"})
    assert ok
    assert reads == [MAX_READ_CHARS * 4 + 1]
    assert result["text"] == ""
    assert result["truncated"] is True


def test_read_file_preserves_text_and_exact_character_boundary(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop, MAX_READ_CHARS

    source = tmp_path / "text.txt"
    loop = CodingAgentLoop(tmp_path)
    source.write_bytes(("\U0001f600" * (MAX_READ_CHARS - 2) + "\r\nx").encode("utf-8"))
    ok, result = loop.execute_tool("read_file", {"path": "text.txt"})
    assert ok
    assert result["text"] == "\U0001f600" * (MAX_READ_CHARS - 2) + "\nx"
    assert result["truncated"] is False

    source.write_text("x" * (MAX_READ_CHARS + 1), encoding="utf-8")
    ok, result = loop.execute_tool("read_file", {"path": "text.txt"})
    assert ok
    assert result["text"] == "x" * MAX_READ_CHARS
    assert result["truncated"] is True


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
    git_tools = {"git_status", "git_diff", "git_log", "git_branch"}
    assert "read_file" in verifier_tools
    assert "write_file" not in verifier_tools
    assert "run_tests" not in verifier_tools
    assert "inspect_dependencies" not in verifier_tools

    analyst_tools = available_coding_tool_ids(specialist_tools("repository_analyst"))
    security_tools = available_coding_tool_ids(specialist_tools("security_reviewer"))
    assert "inspect_dependencies" in analyst_tools
    assert "inspect_dependencies" in security_tools
    for role in ("architect", "repository_analyst", "developer", "verifier"):
        assert git_tools <= set(available_coding_tool_ids(specialist_tools(role)))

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
        "inspect_dependencies",
        "git_status",
        "git_diff",
        "git_log",
        "git_branch",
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


def test_read_only_git_tools_inspect_repository_with_fixed_bounded_commands(tmp_path):
    import subprocess

    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.permissions import TaskPermissions

    def run_git(*args):
        result = subprocess.run(
            ["git", *args],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr

    run_git("init")
    run_git("config", "user.name", "Test User")
    run_git("config", "user.email", "test@example.invalid")
    tracked_file = tmp_path / "tracked.txt"
    tracked_file.write_text("before\n", encoding="utf-8")
    run_git("add", "tracked.txt")
    run_git("commit", "-m", "initial commit")
    tracked_file.write_text("staged\n", encoding="utf-8")
    run_git("add", "tracked.txt")
    tracked_file.write_text("after\n", encoding="utf-8")

    loop = CodingAgentLoop(
        tmp_path,
        permissions=TaskPermissions(allow_file_reads=True, allow_commands=False),
    )
    expected_tools = {
        "git_status": {"branch_status", "entries", "dirty", "truncated"},
        "git_diff": {"diff", "truncated"},
        "git_log": {"commits", "truncated"},
        "git_branch": {"branches", "truncated"},
    }
    for tool_id, expected_keys in expected_tools.items():
        ok, result = loop.execute_tool(tool_id, {})
        assert ok is True
        assert set(result) == expected_keys
        assert result["truncated"] is False, (tool_id, result)

    status_ok, status = loop.execute_tool("git_status", {})
    assert status_ok is True
    assert status["dirty"] is True
    assert any("tracked.txt" in entry for entry in status["entries"])

    diff_ok, diff = loop.execute_tool("git_diff", {})
    assert diff_ok is True
    assert "after" in diff["diff"]

    log_ok, log = loop.execute_tool("git_log", {})
    assert log_ok is True
    assert any("initial commit" in commit for commit in log["commits"])

    branch_ok, branches = loop.execute_tool("git_branch", {})
    assert branch_ok is True
    assert any("*" in branch for branch in branches["branches"])

    tracked_file.write_text("x" * 20_000, encoding="utf-8")
    bounded_ok, bounded = loop.execute_tool("git_diff", {})
    assert bounded_ok is True
    assert len(bounded["diff"]) <= 8_000
    assert bounded["truncated"] is True


def test_read_only_git_tools_report_repository_and_permission_errors(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.permissions import TaskPermissions
    from mordecai.engineering.sandbox import ExecutionPolicy

    loop = CodingAgentLoop(tmp_path)
    ok, result = loop.execute_tool("git_status", {})
    assert ok is False
    assert "git command failed" in result["error"]

    read_disabled_loop = CodingAgentLoop(
        tmp_path,
        permissions=TaskPermissions(allow_file_reads=False),
    )
    denied_ok, denied = read_disabled_loop.execute_tool("git_status", {})
    assert denied_ok is False
    assert "allow_file_reads=False" in denied["error"]

    sandbox_denied_loop = CodingAgentLoop(
        tmp_path,
        sandbox_policy=ExecutionPolicy(
            workspace=tmp_path,
            allowed_commands=frozenset(),
        ),
    )
    sandbox_errors = sandbox_denied_loop.git_runner.validate_argv(["git", "status"])
    assert any("not in allowlist" in error for error in sandbox_errors)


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


def test_dependency_inspection_reads_supported_manifests_and_filters_packages(tmp_path):
    import json

    (tmp_path / "pyproject.toml").write_text(
        "[project]\n"
        "dependencies = ['fastapi>=0.115', 'httpx==0.28']\n"
        "[project.optional-dependencies]\n"
        "dev = ['pytest>=8.3']\n",
        encoding="utf-8",
    )
    (tmp_path / "package.json").write_text(
        json.dumps({
            "dependencies": {"react": "^19.0.0"},
            "devDependencies": {"vitest": "^3.0.0"},
        }),
        encoding="utf-8",
    )
    (tmp_path / "requirements-dev.txt").write_text(
        "uvicorn>=0.32\n-r ../private.txt\n"
        "git+https://example.invalid/repo.git#egg=external\n",
        encoding="utf-8",
    )
    from mordecai.engineering.agent_loop import CodingAgentLoop

    loop = CodingAgentLoop(tmp_path)
    all_ok, all_result = loop.execute_tool("inspect_dependencies", {})
    assert all_ok is True
    assert all_result["dependency_count"] == 6
    assert {item["name"] for item in all_result["dependencies"]} == {
        "fastapi", "httpx", "pytest", "react", "vitest", "uvicorn",
    }
    assert all_result["unsupported_manifests"] == []
    assert all_result["unresolved_entries"] == [{
        "file": "requirements-dev.txt",
        "line": 2,
        "text": "-r ../private.txt",
    }, {
        "file": "requirements-dev.txt",
        "line": 3,
        "text": "git+https://example.invalid/repo.git#egg=external",
    }]

    filtered_ok, filtered = loop.execute_tool(
        "inspect_dependencies",
        {"package": "FASTAPI"},
    )
    assert filtered_ok is True
    assert filtered["dependencies"] == [{
        "name": "fastapi",
        "requirement": "fastapi>=0.115",
        "requirement_truncated": False,
        "source": "pyproject.toml",
        "group": "runtime",
    }]
    read_disabled_loop = CodingAgentLoop(
        tmp_path,
        permissions=TaskPermissions(allow_file_reads=False),
    )
    denied_ok, denied = read_disabled_loop.execute_tool("inspect_dependencies", {})
    assert denied_ok is False
    assert "allow_file_reads=False" in denied["error"]


def test_dependency_inspection_reports_truncation_and_invalid_manifests(tmp_path):
    import json

    from mordecai.engineering.agent_loop import CodingAgentLoop

    dependencies = ", ".join(f"'package-{index}>=1'" for index in range(201))
    (tmp_path / "pyproject.toml").write_text(
        f"[project]\ndependencies = [{dependencies}]\n",
        encoding="utf-8",
    )
    loop = CodingAgentLoop(tmp_path)
    ok, result = loop.execute_tool("inspect_dependencies", {})
    assert ok is True
    assert result["dependency_count"] == 201
    assert len(result["dependencies"]) == 20
    assert result["truncated"] is True

    malformed_root = tmp_path / "malformed"
    malformed_root.mkdir()
    (malformed_root / "pyproject.toml").write_text(
        "[project\ninvalid",
        encoding="utf-8",
    )
    malformed_loop = CodingAgentLoop(malformed_root)
    malformed_ok, malformed = malformed_loop.execute_tool("inspect_dependencies", {})
    assert malformed_ok is False
    assert "invalid pyproject.toml" in malformed["error"]

    unsupported_root = tmp_path / "unsupported"
    unsupported_root.mkdir()
    (unsupported_root / "pom.xml").write_text("<project />", encoding="utf-8")
    unsupported_loop = CodingAgentLoop(unsupported_root)
    unsupported_ok, unsupported = unsupported_loop.execute_tool("inspect_dependencies", {})
    assert unsupported_ok is False
    assert "Detected unsupported manifests: pom.xml" in unsupported["error"]

    oversized_root = tmp_path / "oversized"
    oversized_root.mkdir()
    (oversized_root / "package.json").write_text(
        " " * 256_001,
        encoding="utf-8",
    )
    oversized_loop = CodingAgentLoop(oversized_root)
    oversized_ok, oversized = oversized_loop.execute_tool("inspect_dependencies", {})
    assert oversized_ok is False
    assert "exceeds 256000 bytes" in oversized["error"]

    unicode_root = tmp_path / "unicode"
    unicode_root.mkdir()
    (unicode_root / "package.json").write_text(
        json.dumps(
            {"dependencies": {f"pkg-{index}": "é" * 1_000 for index in range(20)}},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    unicode_loop = CodingAgentLoop(unicode_root)
    unicode_ok, unicode_result = unicode_loop.execute_tool("inspect_dependencies", {})
    assert unicode_ok is True
    assert unicode_result["truncated"] is True
    assert len(json.dumps(unicode_result)) <= 24_000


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


def test_bulk_read_limits_malformed_utf8(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop, MAX_MULTIPLE_READ_CHARS

    bulk = tmp_path / "bulk.txt"
    bulk.write_text("before", encoding="utf-8")
    loop = CodingAgentLoop(tmp_path)
    bulk.write_bytes(b"\xff" * (MAX_MULTIPLE_READ_CHARS * 4 + 1) + b"hidden")

    bulk_ok, bulk_result = loop.execute_tool("read_multiple_files", {"paths": ["bulk.txt"]})
    assert bulk_ok is True
    assert bulk_result["files"][0]["text"] == ""
    assert bulk_result["files"][0]["truncated"] is True


def test_documentation_search_limits_malformed_utf8(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop, MAX_DOCUMENT_FILE_CHARS

    documentation = tmp_path / "guide.md"
    documentation.write_text("before", encoding="utf-8")
    loop = CodingAgentLoop(tmp_path)
    documentation.write_bytes(b"\xff" * (MAX_DOCUMENT_FILE_CHARS * 4 + 1) + b"hidden")

    docs_ok, docs_result = loop.execute_tool("documentation_search", {"query": "hidden"})
    assert docs_ok is True
    assert docs_result["results"] == []
    assert docs_result["truncated"] is True
