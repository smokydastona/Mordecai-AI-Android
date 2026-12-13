"""Node.js 24 floor for every JavaScript-based GitHub Action.

Mordecai has no JS application code (no package.json, no .js sources);
Node exists in this repo only as the GitHub Actions JavaScript runtime.
Upstream `action.yml` files were audited 2026-12-13: checkout@v5,
setup-python@v6, setup-java@v5, setup-android@v4, upload-artifact@v7,
codeql-action@v4 (init/autobuild/analyze) and download-artifact@v8 all
declare `runs.using: node24`. download-artifact@v5/v6 declared node20 --
the one laggard this guard exists to keep upgraded.

This test needs no network and no YAML dependency: it scans the workflow
`uses:` pins and fails if any action drops below the first major verified
to run on Node 24, if an unknown action appears unaudited, or if the
FORCE_JAVASCRIPT_ACTIONS_TO_NODE24 belt-and-braces env is removed.
"""
import re
from pathlib import Path

WORKFLOWS = sorted(Path(".github/workflows").glob("*.yml"))

# First major of each action verified (upstream action.yml) to declare
# `runs.using: node24`. Raising a pin is fine; dropping below is not.
MIN_NODE24_MAJOR = {
    "actions/checkout": 5,
    "actions/setup-python": 6,
    "actions/setup-java": 5,
    "android-actions/setup-android": 4,
    "actions/upload-artifact": 7,
    "actions/download-artifact": 7,  # v5/v6 declared node20; v7+ declare node24
    "github/codeql-action": 4,
}

_USES_RX = re.compile(r"uses:\s*([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)@v(\d+)")


def _repo_of(action_path: str) -> str:
    parts = action_path.split("/")
    return "/".join(parts[:2])  # owner/repo, dropping sub-action (e.g. codeql init)


def test_every_workflow_action_runs_node24_or_newer():
    assert WORKFLOWS, "no workflow files found"
    seen: dict[str, int] = {}
    for workflow in WORKFLOWS:
        text = workflow.read_text(encoding="utf-8")
        assert "FORCE_JAVASCRIPT_ACTIONS_TO_NODE24: true" in text, (
            f"{workflow}: Node 24 force env missing")
        for action_path, major in _USES_RX.findall(text):
            repo = _repo_of(action_path)
            assert repo in MIN_NODE24_MAJOR, (
                f"{workflow}: unaudited action {action_path!r} -- verify its "
                f"upstream action.yml declares node24+ before adding it")
            assert int(major) >= MIN_NODE24_MAJOR[repo], (
                f"{workflow}: {action_path}@v{major} is below the first "
                f"Node 24 major v{MIN_NODE24_MAJOR[repo]}")
            seen[repo] = max(seen.get(repo, 0), int(major))
    # The full audited set must keep being exercised (guards accidental removal).
    assert set(seen) == set(MIN_NODE24_MAJOR), (
        f"action set drift: seen={sorted(seen)} expected={sorted(MIN_NODE24_MAJOR)}")


def test_nvmrc_pins_node_24_or_newer():
    pinned = Path(".nvmrc").read_text(encoding="utf-8").strip().lstrip("v")
    assert int(pinned.split(".")[0]) >= 24
