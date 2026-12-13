"""Phase 2: repository intelligence on a synthetic fixture repo."""
from pathlib import Path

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
    total = sum(p["chars"] for p in packed)
    assert total <= 5000


def test_search_files_finds_line(tmp_path):
    root = _fixture(tmp_path)
    idx, _ = build_index(root)
    hits = idx.search_files(root, r"return 42")
    assert hits and hits[0]["file"] == "pkg/util.py"


def test_real_repo_indexes(tmp_path):
    # Smoke: this repository itself must index without error.
    idx, stats = build_index(Path("."))
    summary = idx.summary()
    assert summary["files"] > 100
    assert summary["symbols"] > 500
    assert "tests/test_policy.py" in idx.tests_for("src/mordecai/policy.py")
