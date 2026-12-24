"""Regression tests for Python 3.12-safe source file traversal in repo_intel.

The previous implementation called ``Path.rglob("*", recurse_symlinks=False)``,
a keyword only available from Python 3.13 onward. Python 3.12 CI failed with
``TypeError: Path.rglob() got an unexpected keyword argument
'recurse_symlinks'`` during collection because importing ``mordecai.main``
triggers repository indexing. These tests lock in the replacement behaviour:
``os.walk(followlinks=False)`` traversal that never descends through symlinked
directories.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from mordecai.engineering.repo_intel import _iter_source_files, build_index


def _write(root: Path, rel: str, text: str = "x = 1\n") -> Path:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def _relative(root: Path, paths: list[Path]) -> set[str]:
    return {p.relative_to(root).as_posix() for p in paths}


def _symlink(link: Path, target: Path, *, directory: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this platform")


def test_regular_and_nested_files_discovered(tmp_path):
    _write(tmp_path, "top.py")
    _write(tmp_path, "pkg/core.py")
    _write(tmp_path, "pkg/deep/util.py")

    found = _relative(tmp_path, _iter_source_files(tmp_path))

    assert found == {"top.py", "pkg/core.py", "pkg/deep/util.py"}


def test_skipped_dirs_and_suffixes_are_excluded(tmp_path):
    _write(tmp_path, "keep.py")
    _write(tmp_path, "build/generated.py")
    _write(tmp_path, "node_modules/dep.js")
    _write(tmp_path, "image.png")

    found = _relative(tmp_path, _iter_source_files(tmp_path))

    assert found == {"keep.py"}


def test_results_are_sorted_and_unique(tmp_path):
    for rel in ["b.py", "a.py", "pkg/z.py", "pkg/a.py"]:
        _write(tmp_path, rel)

    paths = _iter_source_files(tmp_path)
    rels = [p.relative_to(tmp_path).as_posix() for p in paths]

    assert rels == sorted(rels)
    assert len(rels) == len(set(rels))


def test_symlink_to_file_is_indexed(tmp_path):
    target = _write(tmp_path, "real.py")

    _symlink(tmp_path / "link.py", target)

    found = _relative(tmp_path, _iter_source_files(tmp_path))
    assert "real.py" in found
    assert "link.py" in found


def test_symlinked_directory_is_not_descended(tmp_path):
    _write(tmp_path, "holder/secret.py")

    _symlink(tmp_path / "linked", tmp_path / "holder", directory=True)

    found = _relative(tmp_path, _iter_source_files(tmp_path))
    assert "holder/secret.py" in found
    assert not any(rel.startswith("linked/") for rel in found)


def test_cyclic_symlink_does_not_hang(tmp_path):
    _write(tmp_path, "a.py")

    _symlink(tmp_path / "cycle", tmp_path, directory=True)

    found = _relative(tmp_path, _iter_source_files(tmp_path))
    assert "a.py" in found
    assert not any(rel.startswith("cycle/") for rel in found)


def test_broken_symlink_is_skipped(tmp_path):
    _symlink(tmp_path / "broken.py", tmp_path / "does-not-exist.py")

    assert _iter_source_files(tmp_path) == []


def test_symlink_escaping_root_is_not_indexed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("x = 1\n", encoding="utf-8")
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "ok.py").write_text("x = 1\n", encoding="utf-8")

    _symlink(root / "escape.py", outside / "secret.py")

    found = _relative(root, _iter_source_files(root))
    assert found == {"ok.py"}


def test_unicode_and_space_paths(tmp_path):
    _write(tmp_path, "dir with space/file name.py")
    _write(tmp_path, "catalogue_я/файл.py")

    found = _relative(tmp_path, _iter_source_files(tmp_path))

    assert "dir with space/file name.py" in found
    assert "catalogue_я/файл.py" in found


def test_unreadable_directory_is_tolerated(tmp_path):
    if sys.platform == "win32":
        pytest.skip("chmod directory permissions are not effective on Windows")
    _write(tmp_path, "visible.py")
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    _write(blocked, "hidden.py")
    blocked.chmod(0)
    try:
        found = _relative(tmp_path, _iter_source_files(tmp_path))
    finally:
        blocked.chmod(0o755)

    assert "visible.py" in found
    assert "blocked/hidden.py" not in found


def test_build_index_still_indexes_symlinked_workspace(tmp_path):
    _write(tmp_path, "a.py", "def f():\n    return 1\n")
    _symlink(tmp_path / "cycle", tmp_path, directory=True)

    idx, stats = build_index(tmp_path)

    assert "a.py" in idx.files
    assert stats["reparsed"] == 1
