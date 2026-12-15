from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GitWriteContext:
    actor_id: str
    task_id: str
    session_id: str
    expected_head: str


class GitPolicyError(RuntimeError):
    pass


class GitPolicy:
    def __init__(self, workspace_dir: Path) -> None:
        self.workspace_dir = workspace_dir

    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args],
            cwd=self.workspace_dir,
            text=True,
            capture_output=True,
            check=False,
            errors="replace",
        )

    def head(self) -> str:
        result = self._run("rev-parse", "HEAD")
        if result.returncode != 0:
            raise GitPolicyError(result.stderr.strip() or "unable to read HEAD")
        return result.stdout.strip()

    def verify_expected_head(self, context: GitWriteContext) -> None:
        if not re.fullmatch(r"[0-9a-f]{7,64}", context.expected_head):
            raise GitPolicyError("expected_head must be an abbreviated or full commit SHA")
        current = self.head()
        if not current.startswith(context.expected_head.lower()):
            raise GitPolicyError("workspace moved since the operation was planned")

    def staged_commit(
        self,
        context: GitWriteContext,
        files: list[str],
        message: str,
        *,
        allow_push: bool = False,
    ) -> dict[str, object]:
        self.verify_expected_head(context)
        if not files:
            raise GitPolicyError("explicit file list is required")
        if not message.strip():
            raise GitPolicyError("commit message is required")

        workspace_resolved = self.workspace_dir.resolve()
        normalized: list[str] = []
        for file in files:
            path = (workspace_resolved / file).resolve()
            if path == workspace_resolved or workspace_resolved not in path.parents:
                raise GitPolicyError("file is outside the workspace")
            rel = path.relative_to(workspace_resolved).as_posix()
            if rel.startswith(".git/") or rel in {".env", "*.env"}:
                raise GitPolicyError("protected file cannot be committed")
            normalized.append(rel)

        add = self._run("add", "--", *normalized)
        if add.returncode != 0:
            raise GitPolicyError(add.stderr.strip() or "git add failed")
        trailer = (
            f"Mordecai-Actor: {context.actor_id}\n"
            f"Mordecai-Task: {context.task_id}\n"
            f"Mordecai-Session: {context.session_id}"
        )
        commit = self._run("commit", "-m", message.strip(), "-m", trailer)
        if commit.returncode != 0:
            if "nothing to commit" in (commit.stdout + commit.stderr).lower():
                return {"commit": self.head(), "pushed": False, "push": ""}
            raise GitPolicyError(commit.stderr.strip() or commit.stdout.strip() or "git commit failed")
        commit_sha = self.head()

        push_output = ""
        if allow_push:
            branch = self._run("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
            push = self._run("push", "--force-with-lease", "origin", f"HEAD:refs/heads/{branch}")
            if push.returncode != 0:
                raise GitPolicyError(push.stderr.strip() or "git push failed")
            push_output = push.stdout.strip()
        return {"commit": commit_sha, "pushed": bool(allow_push), "push": push_output}
