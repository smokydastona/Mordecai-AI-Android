from pathlib import Path

from mordecai.engineering.patch_engine import PatchEngine
from mordecai.engineering.sandbox import ExecutionPolicy, SandboxRunner


def make_engine(tmp_path: Path) -> PatchEngine:
    policy = ExecutionPolicy(workspace=tmp_path)
    return PatchEngine(SandboxRunner(tmp_path, policy), policy)


def test_patch_engine_applies_valid_hunk(tmp_path):
    (tmp_path / "note.txt").write_text("hello\nworld\n", encoding="utf-8")
    engine = make_engine(tmp_path)

    result = engine.apply_patch("""--- a/note.txt
+++ b/note.txt
@@ -1,2 +1,2 @@
 hello
-world
+Mordecai
""")

    assert result[0].applied is True
    assert (tmp_path / "note.txt").read_text(encoding="utf-8") == "hello\nMordecai\n"


def test_patch_engine_rejects_stale_context(tmp_path):
    (tmp_path / "note.txt").write_text("actual\n", encoding="utf-8")
    engine = make_engine(tmp_path)

    result = engine.apply_patch("""--- a/note.txt
+++ b/note.txt
@@ -1 +1 @@
-old
+new
""")

    assert result[0].applied is False
    assert "context mismatch" in " ".join(result[0].errors)
    assert (tmp_path / "note.txt").read_text(encoding="utf-8") == "actual\n"


def test_patch_engine_rejects_incorrect_line_count(tmp_path):
    (tmp_path / "note.txt").write_text("hello\n", encoding="utf-8")
    engine = make_engine(tmp_path)

    result = engine.apply_patch("""--- a/note.txt
+++ b/note.txt
@@ -1,2 +1,2 @@
 hello
+new
""")

    assert result[0].applied is False
    assert any("line count mismatch" in error for error in result[0].errors)


def test_patch_engine_rejects_traversal(tmp_path):
    engine = make_engine(tmp_path)

    try:
        engine.apply_patch("""--- a/../outside.txt
+++ b/../outside.txt
@@ -1 +1 @@
-old
+new
""")
    except ValueError as exc:
        assert "traversal" in str(exc)
    else:
        raise AssertionError("traversal patch was not rejected")


def test_patch_engine_supports_creation_and_deletion(tmp_path):
    engine = make_engine(tmp_path)
    (tmp_path / "old.txt").write_text("old\n", encoding="utf-8")

    created = engine.apply_patch("""--- /dev/null
+++ b/new.txt
@@ -0,0 +1 @@
+created
""")
    deleted = engine.apply_patch("""--- a/old.txt
+++ /dev/null
@@ -1 +0,0 @@
-old
""")

    assert created[0].applied is True
    assert deleted[0].applied is True
    assert (tmp_path / "new.txt").read_text(encoding="utf-8") == "created\n"
    assert not (tmp_path / "old.txt").exists()


def test_patch_engine_is_transactional_when_one_file_is_invalid(tmp_path):
    (tmp_path / "a.txt").write_text("a\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("b\n", encoding="utf-8")
    engine = make_engine(tmp_path)

    result = engine.apply_patch("""--- a/a.txt
+++ b/a.txt
@@ -1 +1 @@
-a
+A
--- a/b.txt
+++ b/b.txt
@@ -1 +1 @@
-stale
+B
""")

    assert any(not item.applied for item in result)
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "a\n"
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "b\n"
