"""Phase 2: repository intelligence on a synthetic fixture repo."""
from pathlib import Path

import pytest

from mordecai.engineering.repo_intel import build_index, extract_file


def _fixture(tmp_path: Path) -> Path:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pkg" / "core.py").write_text(
        "import pkg.util\n\n"
        "class Engine:\n"
        "    def run(self):\n"
        "        return pkg.util.helper()\n\n"
        "def top_level():\n"
        "    return Engine().run()\n", encoding="utf-8")
    (tmp_path / "pkg" / "util.py").write_text(
        "def helper():\n    return 42\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_core.py").write_text(
        "from pkg.core import Engine\n\ndef test_run():\n    assert Engine().run() == 42\n", encoding="utf-8")
    (tmp_path / "App.kt").write_text(
        "package demo\nimport demo.Engine\nclass MainActivity {\n fun onCreate() {}\n}\n",
        encoding="utf-8")
    return tmp_path


def test_python_symbols_imports_and_calls():
    rec = extract_file("pkg/core.py",
                       "import pkg.util\nclass Engine:\n    def run(self):\n        return helper()\n")
    names = {(s.name, s.kind) for s in rec.symbols}
    assert ("Engine", "class") in names
    assert ("run", "method") in names
    assert "pkg.util" in rec.imports
    assert rec.calls["run"] == ["helper"]


def test_index_maps_tests_and_impact(tmp_path):
    root = _fixture(tmp_path)
    idx, _ = build_index(root)
    assert idx.tests_for("pkg/core.py") == ["tests/test_core.py"]
    impact = idx.change_impact(["pkg/util.py"])
    assert "pkg/core.py" in impact["pkg/util.py"]
    kotlin = idx.files["App.kt"]
    assert any(s.name == "MainActivity" for s in kotlin.symbols)


def test_focus_aware_ranking_prioritizes_focus_and_neighbors(tmp_path):
    from mordecai.engineering.repo_intel import FileRecord, RepoIndex

    idx = RepoIndex(root=str(tmp_path), git_hot_files=[])
    idx.files = {
        "a.py": FileRecord(path="a.py", language="python", sha256="", size=1,
                           imports=["b"], module="a"),
        "b.py": FileRecord(path="b.py", language="python", sha256="", size=1,
                           imports=[], module="b"),
        "unrelated.py": FileRecord(path="unrelated.py", language="python", sha256="", size=1,
                                   imports=[], module="unrelated"),
    }

    ranked = idx.ranked_files(["a.py"], limit=3)
    assert ranked[0]["path"] == "a.py"
    assert ranked[1]["path"] == "b.py"
    assert ranked[2]["path"] == "unrelated.py"


def test_incremental_reindex_reuses_unchanged(tmp_path):
    root = _fixture(tmp_path)
    cache = tmp_path / "cache.json"
    _, stats1 = build_index(root, cache_path=cache)
    assert stats1["reparsed"] >= 4
    _, stats2 = build_index(root, cache_path=cache)
    assert stats2["reparsed"] == 0 and stats2["reused"] >= 4
    (root / "pkg" / "util.py").write_text("def helper():\n    return 43\n", encoding="utf-8")
    _, stats3 = build_index(root, cache_path=cache)
    assert stats3["reparsed"] == 1


def test_context_selection_ranks_symbol_match_first(tmp_path):
    root = _fixture(tmp_path)
    idx, _ = build_index(root)
    packed = idx.select_context(root, "fix Engine run behaviour", budget_chars=5000)
    assert packed and packed[0]["file"] == "pkg/core.py"
    assert "class Engine" in packed[0]["text"]
    total = sum(p["chars"] for p in packed)
    assert total <= 5000


def test_search_files_finds_line(tmp_path):
    root = _fixture(tmp_path)
    idx, _ = build_index(root)
    hits = idx.search_files(root, r"return 42")
    assert hits and hits[0]["file"] == "pkg/util.py"


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("search_files", {"pattern": "secret"}),
        ("find_references", {"name": "secret"}),
        ("repository_context", {"query": "Engine", "budget_chars": 1000}),
    ],
)
def test_agent_repo_search_and_context_reject_index_path_escape(tmp_path, tool, args):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    from mordecai.engineering.repo_intel import FileRecord, RepoIndex, Symbol

    root = tmp_path / "workspace"
    root.mkdir()
    (tmp_path / "outside.py").write_text("class Engine:\n    secret = 42\n", encoding="utf-8")
    index = RepoIndex(root=str(root))
    index.files["../outside.py"] = FileRecord(
        path="../outside.py", language="python", sha256="", size=30,
        symbols=[Symbol(name="Engine", kind="class", file="../outside.py", line=1)],
    )
    loop = CodingAgentLoop(root, index=index)

    ok, result = loop.execute_tool(tool, args)
    assert ok is False
    assert "escapes workspace" in result["error"]


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("search_files", {"pattern": "secret"}),
        ("repository_context", {"query": "Engine", "budget_chars": 1000}),
    ],
)
def test_agent_repo_reads_recheck_resolved_target(tmp_path, monkeypatch, tool, args):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    root = tmp_path / "workspace"
    root.mkdir()
    source = root / "engine.py"
    source.write_text("class Engine:\n    pass\n", encoding="utf-8")
    outside = tmp_path / "outside.py"
    outside.write_text("secret = 42\n", encoding="utf-8")
    loop = CodingAgentLoop(root)
    original_resolve = Path.resolve

    def resolve(path, *args, **kwargs):
        if path == source:
            return outside
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)
    ok, result = loop.execute_tool(tool, args)
    assert ok is False
    assert "escapes workspace" in result["error"]


def test_agent_repo_search_rejects_replaced_symlink(tmp_path):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    root = tmp_path / "workspace"
    root.mkdir()
    source = root / "engine.py"
    source.write_text("class Engine:\n    pass\n", encoding="utf-8")
    outside = tmp_path / "outside.py"
    outside.write_text("secret = 42\n", encoding="utf-8")
    loop = CodingAgentLoop(root)
    source.unlink()
    try:
        source.symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"file symlinks unavailable: {exc}")

    ok, result = loop.execute_tool("search_files", {"pattern": "secret"})
    assert ok is False
    assert "escapes workspace" in result["error"]


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("search_files", {"pattern": "secret"}),
        ("repository_context", {"query": "Engine", "budget_chars": 1000}),
    ],
)
def test_agent_repo_reads_reject_files_that_grow_after_indexing(tmp_path, tool, args):
    from mordecai.engineering.agent_loop import CodingAgentLoop
    source = tmp_path / "engine.py"
    source.write_text("class Engine:\n    pass\n", encoding="utf-8")
    loop = CodingAgentLoop(tmp_path)
    source.write_bytes(b"x" * 512_001)

    ok, result = loop.execute_tool(tool, args)
    assert ok is False
    assert "exceeds" in result["error"]


def test_context_engine_reads_real_repo_index(tmp_path):
    from mordecai.engineering.context_engine import ContextEngine

    root = _fixture(tmp_path)
    idx, _ = build_index(root)
    items = ContextEngine(idx).select_context("Engine run helper")
    assert items
    assert any(item.file_path.name == "core.py" for item in items)
    assert all(item.token_estimate > 0 for item in items)


def test_context_engine_reads_relative_changed_file_from_workspace(tmp_path):
    from mordecai.engineering.context_engine import ContextEngine

    root = tmp_path / "workspace"
    root.mkdir()
    (root / "inside.py").write_text("inside = True\n", encoding="utf-8")
    idx, _ = build_index(root)
    engine = ContextEngine(idx)

    items = engine.select_context("unmatched", changed_files=[Path("inside.py")])
    assert items[0].file_path == root / "inside.py"
    assert items[0].snippet == "inside = True"


def test_context_engine_rejects_external_changed_file(tmp_path):
    from mordecai.engineering.context_engine import ContextEngine

    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("secret = True\n", encoding="utf-8")
    idx, _ = build_index(root)
    with pytest.raises(PermissionError, match="escapes workspace"):
        ContextEngine(idx).select_context("unmatched", changed_files=[outside])


def test_context_engine_reports_missing_changed_file(tmp_path):
    from mordecai.engineering.context_engine import ContextEngine

    idx, _ = build_index(tmp_path)
    with pytest.raises(FileNotFoundError):
        ContextEngine(idx).select_context("unmatched", changed_files=[Path("missing.py")])


def test_context_engine_rejects_file_growth_after_indexing(tmp_path):
    from mordecai.engineering.context_engine import ContextEngine

    source = tmp_path / "engine.py"
    source.write_text("class Engine:\n    pass\n", encoding="utf-8")
    idx, _ = build_index(tmp_path)
    source.write_bytes(b"x" * 512_001)

    with pytest.raises(OSError, match="exceeds"):
        ContextEngine(idx).select_context("Engine")


def test_real_repo_indexes(tmp_path):
    # Smoke: this repository itself must index without error.
    idx, stats = build_index(Path("."))
    summary = idx.summary()
    assert summary["files"] > 100
    assert summary["symbols"] > 500
    assert "tests/test_policy.py" in idx.tests_for("src/mordecai/policy.py")


def test_multi_language_extraction():
    go = extract_file("main.go", 'package main\nimport "fmt"\nfunc Run() { fmt.Println() }\ntype S struct{}\n')
    assert "fmt" in go.imports
    assert any(s.name == "Run" for s in go.symbols)

    rs = extract_file("lib.rs", "use std::collections::HashMap;\npub fn parse() {}\n")
    assert "std::collections::HashMap" in rs.imports
    assert any(s.name == "parse" for s in rs.symbols)

    ts = extract_file("app.ts", "import { x } from './mod';\nexport const handler = () => 1;\n")
    assert "./mod" in ts.imports
    assert any(s.name == "handler" for s in ts.symbols)

    java = extract_file("Svc.java", "class Svc {\n  public int compute(int n) { return n; }\n}\n")
    assert any(s.name == "compute" and s.kind == "method" for s in java.symbols)

    c = extract_file("util.c", "static int helper(int n) { return n; }\nint main(void) { return helper(1); }\n")
    assert any(s.name == "helper" for s in c.symbols)
    assert any(s.name == "main" for s in c.symbols)

    cpp = extract_file("w.cpp", "namespace demo {\nclass Widget {\n public:\n  void draw() {}\n};\n}\n")
    assert any(s.name == "Widget" for s in cpp.symbols)
    assert any(s.name == "draw" for s in cpp.symbols)

    sql = extract_file("schema.sql", "CREATE TABLE users (id INT);\nSELECT * FROM orders;\n")
    assert any(s.name == "users" for s in sql.symbols)
    assert "orders" in sql.imports


def test_corrupt_cache_records_are_skipped_not_fatal(tmp_path):
    root = _fixture(tmp_path)
    cache = tmp_path / "cache.json"
    cache.write_text('{"root": "x", "files": {"a.py": {"bogus": 1}, '
                     '"b.py": {"sha256": "s", "symbols": [{"name": 1}]}, "c.py": 42}}',
                     encoding="utf-8")
    idx, stats = build_index(root, cache_path=cache)  # must not raise
    assert "pkg/core.py" in idx.files  # healthy files still index


def test_impact_detailed_includes_tests(tmp_path):
    root = _fixture(tmp_path)
    idx, _ = build_index(root)
    detailed = idx.change_impact_detailed(["pkg/core.py"])
    assert detailed["pkg/core.py"]["tests"] == ["tests/test_core.py"]
    assert detailed["pkg/core.py"]["dependents_confidence"] == "heuristic"
    # Backwards-compatible list API unchanged.
    assert isinstance(idx.change_impact(["pkg/util.py"])["pkg/util.py"], list)
