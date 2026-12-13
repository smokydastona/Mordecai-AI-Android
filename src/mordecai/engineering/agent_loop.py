"""Phase 4b -- bounded tool-calling agent loop over the live provider layer.

This is the loop the runtime lacks today: a model may request tools, the
loop executes them under policy, feeds results back, and repeats until the
model answers or the step budget is exhausted. Guarantees:

* every tool runs confined to ``workspace`` (path checks resolve symlinks
  and refuse escapes; commands go through :class:`SandboxRunner` argv
  allowlist, never a shell);
* file writes are OFF unless ``allow_file_writes=True`` is passed by the
  operator/caller explicitly;
* tool failures are returned to the model as classified results (and
  recorded), never raised mid-loop or silently swallowed;
* the loop is hard-bounded by ``max_steps`` model turns;
* paid providers need ``allow_paid=True`` (enforced in the routing layer).

Tools (OpenAI function format; Ollama accepts the same shapes):
``read_file``, ``search_files``, ``write_file``, ``run_command``.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from mordecai.engineering.repo_intel import RepoIndex, build_index
from mordecai.engineering.routing import ProviderProfile, chat_completion_tools
from mordecai.engineering.sandbox import (
    ExecutionPolicy, SandboxDenied, SandboxRunner, redact,
)

MAX_READ_CHARS = 20_000
MAX_WRITE_CHARS = 100_000
MAX_TOOL_RESULT_CHARS = 24_000

CODING_TOOLS: list[dict] = [
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read a UTF-8 text file inside the workspace (bounded).",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Workspace-relative path"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "search_files",
        "description": "Regex-search workspace files; returns file:line matches.",
        "parameters": {"type": "object", "properties": {
            "pattern": {"type": "string", "description": "Python regex"}},
            "required": ["pattern"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Create or overwrite a file inside the workspace (only when writes are enabled).",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"}},
            "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "run_command",
        "description": "Run an allowlisted argv command in the workspace sandbox (no shell).",
        "parameters": {"type": "object", "properties": {
            "argv": {"type": "array", "items": {"type": "string"},
                     "description": "e.g. [\"python3\", \"-m\", \"pytest\", \"-q\"]"}},
            "required": ["argv"]}}},
]


class AgentLoopError(RuntimeError):
    pass


@dataclass
class AgentResult:
    content: str
    finished: bool
    steps: int
    tool_log: list[dict] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"content": self.content, "finished": self.finished,
                "steps": self.steps, "tool_log": self.tool_log}


class CodingAgentLoop:
    """Stateful executor bound to one workspace + index + sandbox policy."""

    def __init__(self, workspace: Path | str, *,
                 allow_file_writes: bool = False,
                 sandbox_policy: ExecutionPolicy | None = None,
                 index: RepoIndex | None = None,
                 audit_path: Path | None = None) -> None:
        self.workspace = Path(workspace).resolve()
        if not self.workspace.is_dir():
            raise AgentLoopError(f"workspace is not a directory: {self.workspace}")
        self.allow_file_writes = allow_file_writes
        self.policy = sandbox_policy or ExecutionPolicy(workspace=self.workspace)
        self.runner = SandboxRunner(self.policy, audit_path=audit_path)
        self.index = index
        if self.index is None:
            self.index, _ = build_index(self.workspace)

    # -- confinement -------------------------------------------------------
    def _confine(self, rel_path: str) -> Path:
        if not isinstance(rel_path, str) or not rel_path.strip():
            raise AgentLoopError("path must be a non-empty string")
        target = (self.workspace / rel_path).resolve()
        if target != self.workspace and self.workspace not in target.parents:
            raise AgentLoopError(f"path escapes workspace: {rel_path[:120]!r}")
        return target

    # -- tools -------------------------------------------------------------
    def execute_tool(self, name: str, args: dict) -> tuple[bool, dict]:
        """Execute one tool call; returns (ok, payload). Never raises for
        model-caused problems -- the model gets the classified failure."""
        try:
            if not isinstance(args, dict):
                raise AgentLoopError("tool arguments must be an object")
            if name == "read_file":
                payload = self._tool_read_file(args)
            elif name == "search_files":
                payload = self._tool_search_files(args)
            elif name == "write_file":
                payload = self._tool_write_file(args)
            elif name == "run_command":
                payload = self._tool_run_command(args)
            else:
                raise AgentLoopError(f"unknown tool {name!r}")
            return True, payload
        except AgentLoopError as exc:
            return False, {"error": str(exc)}
        except SandboxDenied as exc:
            return False, {"error": f"sandbox-denied: {exc}"}
        except re.error as exc:
            return False, {"error": f"invalid regex: {exc}"}
        except OSError as exc:
            return False, {"error": f"{type(exc).__name__}: {exc}"}

    def _tool_read_file(self, args: dict) -> dict:
        target = self._confine(str(args.get("path") or ""))
        if not target.is_file():
            raise AgentLoopError(f"not a file: {args.get('path')!r}")
        text = target.read_text(encoding="utf-8", errors="ignore")
        truncated = len(text) > MAX_READ_CHARS
        return {"path": str(args.get("path")), "text": text[:MAX_READ_CHARS],
                "truncated": truncated}

    def _tool_search_files(self, args: dict) -> dict:
        pattern = str(args.get("pattern") or "")
        if not pattern:
            raise AgentLoopError("pattern is required")
        assert self.index is not None
        hits = self.index.search_files(self.workspace, pattern, limit=50)
        return {"pattern": pattern, "hits": hits}

    def _tool_write_file(self, args: dict) -> dict:
        if not self.allow_file_writes:
            raise AgentLoopError(
                "write_file is disabled for this loop (allow_file_writes=False)")
        content = args.get("content")
        if not isinstance(content, str):
            raise AgentLoopError("content must be a string")
        if len(content) > MAX_WRITE_CHARS:
            raise AgentLoopError(f"content exceeds {MAX_WRITE_CHARS} chars")
        target = self._confine(str(args.get("path") or ""))
        target.parent.mkdir(parents=True, exist_ok=True)
        # Re-check after mkdir: a symlinked parent must not redirect out.
        self._confine(str(args.get("path") or ""))
        target.write_text(content, encoding="utf-8")
        return {"path": str(args.get("path")), "bytes_written": len(content.encode("utf-8"))}

    def _tool_run_command(self, args: dict) -> dict:
        argv = args.get("argv")
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            raise AgentLoopError("argv must be a non-empty list of strings")
        result = self.runner.run(argv)
        return {"argv": [redact(a) for a in argv], "exit_code": result.exit_code,
                "timed_out": result.timed_out, "stdout": result.stdout[:MAX_TOOL_RESULT_CHARS],
                "stderr": result.stderr[:MAX_TOOL_RESULT_CHARS]}

    # -- loop ---------------------------------------------------------------
    def run(self, profile: ProviderProfile, messages: list[dict], *,
            transport: Callable | None = None, api_key: str = "",
            max_steps: int = 8, allow_paid: bool = False,
            timeout_s: float = 30.0, max_retries: int = 2,
            sleep: Callable | None = None) -> AgentResult:
        if max_steps < 1:
            raise AgentLoopError("max_steps must be >= 1")
        transcript = [dict(m) for m in messages]
        tool_log: list[dict] = []
        last_content = ""
        for step in range(1, max_steps + 1):
            result = chat_completion_tools(
                profile, transcript, CODING_TOOLS, transport=transport,
                api_key=api_key, timeout_s=timeout_s, max_retries=max_retries,
                allow_paid=allow_paid, sleep=sleep)
            last_content = result.content
            if not result.tool_calls:
                return AgentResult(content=result.content, finished=True,
                                   steps=step, tool_log=tool_log, messages=transcript)
            transcript.append({
                "role": "assistant",
                "content": result.content or None,
                "tool_calls": [
                    {"id": tc["id"], "type": "function",
                     "function": {"name": tc["name"],
                                  "arguments": json.dumps(tc["arguments"])}}
                    for tc in result.tool_calls],
            })
            for tc in result.tool_calls:
                ok, payload = self.execute_tool(tc["name"], tc["arguments"])
                tool_log.append({"step": step, "tool": tc["name"], "ok": ok,
                                 "arguments": {k: (redact(str(v))[:300])
                                               for k, v in tc["arguments"].items()}})
                transcript.append({
                    "role": "tool", "tool_call_id": tc["id"],
                    "content": json.dumps(payload)[:MAX_TOOL_RESULT_CHARS],
                })
        return AgentResult(
            content=last_content, finished=False, steps=max_steps,
            tool_log=tool_log, messages=transcript)


def coding_system_prompt(workspace: Path | str) -> str:
    return (
        "You are Mordecai's coding agent. Work inside the workspace "
        f"{Path(workspace).resolve()}. Use read_file/search_files to inspect "
        "before editing, run_command (allowlisted argv, no shell) to execute "
        "tests, and write_file only when the task requires changes. "
        "Base every claim on tool output; when tests fail, diagnose from "
        "their output instead of guessing.")


__all__ = ["CODING_TOOLS", "AgentLoopError", "AgentResult", "CodingAgentLoop",
           "coding_system_prompt"]
