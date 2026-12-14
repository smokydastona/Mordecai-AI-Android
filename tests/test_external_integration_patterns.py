from pathlib import Path

from mordecai.engineering.repo_intel import FileRecord, RepoIndex, Symbol
from mordecai.engineering.stop_switch import EngineeringStopSwitch


def test_blast_radius_returns_cited_heuristic_edges():
    idx = RepoIndex(root=".")
    idx.files = {
        "pkg/util.py": FileRecord(path="pkg/util.py", language="python", sha256="", size=1, imports=[], module="pkg.util"),
        "pkg/core.py": FileRecord(path="pkg/core.py", language="python", sha256="", size=1, imports=["pkg.util"], module="pkg.core"),
        "tests/test_core.py": FileRecord(path="tests/test_core.py", language="python", sha256="", size=1, imports=["pkg.core"], module="tests.test_core"),
    }

    radius = idx.blast_radius("pkg/util.py", max_depth=3)

    assert radius["root"] == "pkg/util.py"
    assert "pkg/core.py" in radius["nodes"]
    assert "tests/test_core.py" in radius["nodes"]
    assert radius["confidence"] == "heuristic"
    assert all(edge["citation"].startswith("[cite:") for edge in radius["edges"])


def test_select_context_returns_citation(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "core.py").write_text("class Engine:\n    pass\n", encoding="utf-8")
    idx = RepoIndex(root=str(tmp_path), files={
        "pkg/core.py": FileRecord(path="pkg/core.py", language="python", sha256="", size=23,
                                   symbols=[Symbol(name="Engine", kind="class", file="pkg/core.py", line=1)],
                                   imports=[], module="pkg.core"),
    })

    packed = idx.select_context(tmp_path, "Engine", budget_chars=2000)

    assert packed
    assert packed[0]["citation"] == "[cite:pkg/core.py:1-2]"


def test_engineering_stop_switch_is_fail_closed(tmp_path):
    switch = EngineeringStopSwitch(tmp_path / "state")

    assert switch.status()["stopped"] is False
    activated = switch.activate("operator maintenance")
    assert activated["stopped"] is True
    assert switch.is_stopped() is True
    assert switch.status()["reason"] == "operator maintenance"

    cleared = switch.clear()
    assert cleared["stopped"] is False
    assert switch.is_stopped() is False
