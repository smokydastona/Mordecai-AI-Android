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

import base64
import difflib
import hashlib
import json
import os
import re
import time
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable

from mordecai.engineering.repo_intel import RepoIndex, build_index
from mordecai.engineering.snapshot_store import SnapshotStore, SnapshotError
from mordecai.engineering.permissions import TaskPermissions
from mordecai.engineering.tool_registry import authorize_tool, default_tool_registry
from mordecai.engineering.routing import ProviderProfile, chat_completion_tools
from mordecai.engineering.sandbox import (
    ExecutionPolicy, SandboxDenied, SandboxRunner, isolation_status, redact,
)

MAX_READ_CHARS = 20_000
MAX_MULTIPLE_READ_FILES = 5
MAX_MULTIPLE_READ_CHARS = 4_000
MAX_WRITE_CHARS = 100_000
MAX_TOOL_RESULT_CHARS = 24_000
MAX_REPOSITORY_CONTEXT_CHARS = 12_000
MAX_DOCUMENTATION_SEARCH_FILES = 100
MAX_DOCUMENTATION_SEARCH_RESULTS = 20
MAX_DOCUMENTATION_SNIPPET_CHARS = 160
MAX_DOCUMENT_FILE_CHARS = 64_000
MAX_DEPENDENCY_MANIFEST_FILES = 12
MAX_DEPENDENCY_MANIFEST_BYTES = 256_000
MAX_DEPENDENCY_RESULTS = 20
MAX_DEPENDENCY_RESULT_CHARS = 200
MAX_UNRESOLVED_DEPENDENCY_ENTRIES = 10
MAX_GIT_STATUS_CHARS = 12_000
MAX_GIT_DIFF_CHARS = 8_000
MAX_GIT_LOG_CHARS = 12_000
MAX_GIT_BRANCH_CHARS = 8_000
MAX_GIT_LIST_ENTRIES = 100


def _read_bounded_text(path: Path, max_chars: int) -> tuple[str, bool]:
    max_bytes = max_chars * 4
    with path.open("rb") as stream:
        data = stream.read(max_bytes + 1)
    text = data[:max_bytes].decode("utf-8", errors="ignore")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text[:max_chars], len(data) > max_bytes or len(text) > max_chars


_TOOL_HANDLERS = {
    "read_file": "_tool_read_file",
    "search_files": "_tool_search_files",
    "write_file": "_tool_write_file",
    "run_command": "_tool_run_command",
    "get_diff": "_tool_get_diff",
    "rollback_file": "_tool_rollback_file",
    "list_files": "_tool_list_files",
    "create_file": "_tool_create_file",
    "delete_file": "_tool_delete_file",
    "find_symbol": "_tool_find_symbol",
    "repository_tree": "_tool_list_files",
    "read_multiple_files": "_tool_read_multiple_files",
    "find_references": "_tool_find_references",
    "get_file_metadata": "_tool_get_file_metadata",
    "detect_project_type": "_tool_detect_project_type",
    "get_execution_capabilities": "_tool_get_execution_capabilities",
    "repository_context": "_tool_repository_context",
    "documentation_search": "_tool_documentation_search",
    "inspect_dependencies": "_tool_inspect_dependencies",
    "git_status": "_tool_git_status",
    "git_diff": "_tool_git_diff",
    "git_log": "_tool_git_log",
    "git_branch": "_tool_git_branch",
}


def available_coding_tool_ids(
    allowed_tools: Iterable[str] | None = None,
    permissions: TaskPermissions | None = None,
) -> tuple[str, ...]:
    allowed = None if allowed_tools is None else set(allowed_tools)
    selected = (
        tool_id for tool_id in _TOOL_HANDLERS
        if allowed is None or tool_id in allowed
    )
    if permissions is None:
        return tuple(selected)
    authorized: list[str] = []
    for tool_id in selected:
        try:
            authorize_tool(tool_id, permissions)
        except PermissionError:
            continue
        authorized.append(tool_id)
    return tuple(authorized)


def _provider_tools(
    allowed_tools: Iterable[str] | None = None,
    permissions: TaskPermissions | None = None,
) -> list[dict]:
    return default_tool_registry().provider_tools(
        available_coding_tool_ids(allowed_tools, permissions)
    )


CODING_TOOLS: list[dict] = _provider_tools()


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
                 audit_path: Path | None = None,
                 snapshots_dir: Path | None = None,
                 allowed_tools: tuple[str, ...] | None = None,
                 permissions: TaskPermissions | None = None,
                 stop_check: Callable[[], bool] | None = None) -> None:
        self.workspace = Path(workspace).resolve()
        if not self.workspace.is_dir():
            raise AgentLoopError(f"workspace is not a directory: {self.workspace}")
        self.allow_file_writes = allow_file_writes
        self.stop_check = stop_check
        self.permissions = permissions or TaskPermissions(
            allow_file_writes=allow_file_writes,
        )
        if not self.permissions.allow_file_writes:
            self.allow_file_writes = False
        self.policy = sandbox_policy or ExecutionPolicy(workspace=self.workspace)
        self.runner = SandboxRunner(self.policy, audit_path=audit_path)
        git_policy = replace(
            self.policy,
            timeout_seconds=min(self.policy.timeout_seconds, 10.0),
            max_stdout_chars=min(self.policy.max_stdout_chars, 16_000),
            max_stderr_chars=min(self.policy.max_stderr_chars, 2_000),
            extra_env={
                **self.policy.extra_env,
                "GIT_OPTIONAL_LOCKS": "0",
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
            },
        )
        self.git_runner = SandboxRunner(git_policy, audit_path=audit_path)
        self.index = index
        self._write_snapshots: dict[Path, str | None] = {}
        self.snapshots_dir = (snapshots_dir or (self.workspace / ".mordecai" / "agent-snapshots" / "loop")).resolve()
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        self.snapshot_store = SnapshotStore(self.workspace, self.snapshots_dir)
        self._snapshot_task_id = self.snapshots_dir.name if self.snapshots_dir.name != "loop" else "loop"
        self.allowed_tools = set(allowed_tools) if allowed_tools is not None else None
        self._load_snapshots()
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

    def _confine_mutation(self, rel_path: str) -> Path:
        target = self._confine(rel_path)
        if (self.workspace / rel_path).is_symlink():
            raise AgentLoopError("refusing symlink target")
        return target

    # -- tools -------------------------------------------------------------
    def execute_tool(self, name: str, args: dict) -> tuple[bool, dict]:
        """Execute one tool call; returns (ok, payload). Never raises for
        model-caused problems -- the model gets the classified failure."""
        try:
            if self.stop_check and self.stop_check():
                raise AgentLoopError("engineering execution stopped by operator")
            if not isinstance(args, dict):
                raise AgentLoopError("tool arguments must be an object")
            if self.allowed_tools is not None and name not in self.allowed_tools:
                raise AgentLoopError(f"tool {name!r} is not allowed for this specialist role")
            authorize_tool(name, self.permissions)
            handler_name = _TOOL_HANDLERS.get(name)
            if handler_name is None:
                raise AgentLoopError(f"unknown tool {name!r}")
            payload = getattr(self, handler_name)(args)
            return True, payload
        except AgentLoopError as exc:
            return False, {"error": str(exc)}
        except PermissionError as exc:
            return False, {"error": str(exc)}
        except SandboxDenied as exc:
            return False, {"error": f"sandbox-denied: {exc}"}
        except re.error as exc:
            return False, {"error": f"invalid regex: {exc}"}
        except OSError as exc:
            return False, {"error": f"{type(exc).__name__}: {exc}"}

    def _tool_read_file(self, args: dict) -> dict:
        if not self.permissions.allow_file_reads:
            raise AgentLoopError("read_file is disabled (allow_file_reads=False)")
        target = self._confine(str(args.get("path") or ""))
        if not target.is_file():
            raise AgentLoopError(f"not a file: {args.get('path')!r}")
        text, truncated = _read_bounded_text(target, MAX_READ_CHARS)
        return {"path": str(args.get("path")), "text": text,
                "truncated": truncated}

    def _tool_read_multiple_files(self, args: dict) -> dict:
        if not self.permissions.allow_file_reads:
            raise AgentLoopError("read_multiple_files is disabled (allow_file_reads=False)")
        paths = args.get("paths")
        if not isinstance(paths, list) or not paths:
            raise AgentLoopError("paths must be a non-empty list of file paths")
        if len(paths) > MAX_MULTIPLE_READ_FILES:
            raise AgentLoopError(
                f"read_multiple_files accepts at most {MAX_MULTIPLE_READ_FILES} paths")
        if any(not isinstance(path, str) or not path.strip() for path in paths):
            raise AgentLoopError("each path must be a non-empty string")

        files: list[dict] = []
        for rel_path in paths:
            target = self._confine(rel_path)
            if not target.is_file():
                raise AgentLoopError(f"not a file: {rel_path!r}")
            text, truncated = _read_bounded_text(target, MAX_MULTIPLE_READ_CHARS)
            files.append({
                "path": target.relative_to(self.workspace).as_posix(),
                "text": text,
                "truncated": truncated,
            })
        return {"files": files}

    def _tool_search_files(self, args: dict) -> dict:
        pattern = str(args.get("pattern") or "")
        if not pattern:
            raise AgentLoopError("pattern is required")
        assert self.index is not None
        hits = self.index.search_files(self.workspace, pattern, limit=50)
        return {"pattern": pattern, "hits": hits}

    def _tool_write_file(self, args: dict) -> dict:
        if not self.allow_file_writes or not self.permissions.allow_file_writes:
            raise AgentLoopError(
                "write_file is disabled for this loop (allow_file_writes=False)")
        content = args.get("content")
        if not isinstance(content, str):
            raise AgentLoopError("content must be a string")
        if len(content) > MAX_WRITE_CHARS:
            raise AgentLoopError(f"content exceeds {MAX_WRITE_CHARS} chars")
        rel = str(args.get("path") or "")
        target = self._confine_mutation(rel)
        if target.exists() and not target.is_file():
            raise AgentLoopError("target is not a regular file")
        if target.is_file():
            original_bytes = target.read_bytes()
            if b"\x00" in original_bytes:
                raise AgentLoopError("refusing binary file modification")
            original = original_bytes.decode("utf-8")
            original_sha256 = hashlib.sha256(original_bytes).hexdigest()
        else:
            original = None
            original_sha256 = None
        if "\x00" in content:
            raise AgentLoopError("refusing unsupported binary content")
        self._write_snapshots.setdefault(target, original)
        self._persist_snapshot(target, original, original_sha256)
        try:
            self.snapshot_store.capture_before_write(self._snapshot_task_id, target)
        except SnapshotError as exc:
            raise AgentLoopError(str(exc))
        target.parent.mkdir(parents=True, exist_ok=True)
        # Re-check after mkdir: a symlinked parent may redirect out.
        if self._confine_mutation(rel) != target:
            raise AgentLoopError("write target changed")
        tmp = target.with_name(target.name + ".mordecai-write.tmp")
        tmp.write_text(content, encoding="utf-8", newline="")
        tmp.replace(target)
        try:
            self.snapshot_store.record_successful_write(self._snapshot_task_id, target)
        except SnapshotError as exc:
            raise AgentLoopError(str(exc))
        return {"path": str(args.get("path")), "bytes_written": len(content.encode("utf-8")),
                "snapshot_dir": str(self.snapshots_dir)}

    def _load_snapshots(self) -> None:
        for path in sorted(self.snapshots_dir.glob("*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                rel = str(record["path"])
                target = self._confine(rel)
                original = None
                if record.get("existed"):
                    original = base64.b64decode(str(record["original_b64"] or "")).decode("utf-8")
                self._write_snapshots[target] = original
            except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError, AgentLoopError):
                continue

    def _persist_snapshot(self, target: Path, original: str | None, original_sha256: str | None) -> None:
        rel = target.relative_to(self.workspace).as_posix()
        key = hashlib.sha256(rel.encode("utf-8")).hexdigest()
        record = {
            "version": 1,
            "path": rel,
            "existed": original is not None,
            "sha256": original_sha256,
            "original_b64": base64.b64encode(original.encode("utf-8")).decode("ascii") if original is not None else None,
        }
        path = self.snapshots_dir / f"{key}.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(record, sort_keys=True), encoding="utf-8")
        tmp.replace(path)

    def _tool_get_diff(self, args: dict) -> dict:
        requested = str(args.get("path") or "").strip()
        diffs: list[str] = []
        for target, original in sorted(self._write_snapshots.items(), key=lambda item: str(item[0])):
            rel = target.relative_to(self.workspace).as_posix()
            if requested and rel != requested.replace("\\", "/"):
                continue
            current_target = self._confine(rel)
            if current_target != target:
                raise AgentLoopError(f"snapshot target changed: {rel!r}")
            current = current_target.read_text(encoding="utf-8", errors="ignore") if current_target.is_file() else ""
            before = original if original is not None else ""
            diffs.extend(difflib.unified_diff(
                before.splitlines(keepends=True), current.splitlines(keepends=True),
                fromfile=f"a/{rel}", tofile=f"b/{rel}"))
        return {"diff": "".join(diffs), "changed_files": len(self._write_snapshots)}

    def _tool_list_files(self, args: dict) -> dict:
        rel = str(args.get("path") or "").strip()
        directory = self._confine(rel) if rel else self.workspace
        if not directory.is_dir():
            raise AgentLoopError("directory does not exist")
        files: list[str] = []
        for path in sorted(directory.rglob("*"), key=lambda item: str(item)):
            if len(files) >= 500:
                break
            if path.is_symlink():
                continue
            if path.is_file():
                resolved = path.resolve()
                if resolved == self.workspace or self.workspace not in resolved.parents:
                    continue
                files.append(resolved.relative_to(self.workspace).as_posix())
        return {"path": rel or ".", "files": files, "truncated": len(files) >= 500}

    def _tool_find_references(self, args: dict) -> dict:
        name = args.get("name")
        if not isinstance(name, str) or not name.strip():
            raise AgentLoopError("name must be a non-empty string")
        if len(name) > 200:
            raise AgentLoopError("name exceeds 200 characters")
        limit = args.get("limit", 50)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise AgentLoopError("limit must be an integer between 1 and 100")
        assert self.index is not None
        references = self.index.search_files(
            self.workspace,
            re.escape(name),
            limit=limit,
        )
        return {"name": name, "references": references}

    def _tool_repository_context(self, args: dict) -> dict:
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            raise AgentLoopError("query must be a non-empty string")
        if len(query) > 500:
            raise AgentLoopError("query exceeds 500 characters")
        budget_chars = args.get("budget_chars", 8_000)
        if (
            not isinstance(budget_chars, int)
            or isinstance(budget_chars, bool)
            or not 1_000 <= budget_chars <= MAX_REPOSITORY_CONTEXT_CHARS
        ):
            raise AgentLoopError("budget_chars must be an integer between 1,000 and 12,000")
        assert self.index is not None
        context = self.index.select_context(
            self.workspace,
            query,
            budget_chars=budget_chars,
        )
        return {"query": query, "context": context}

    def _tool_documentation_search(self, args: dict) -> dict:
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            raise AgentLoopError("query must be a non-empty string")
        if len(query) > 200:
            raise AgentLoopError("query exceeds 200 characters")
        query = query.strip()

        assert self.index is not None
        documentation_suffixes = {".md", ".rst", ".txt", ".adoc"}
        all_documentation_files = [
            rel for rel in sorted(self.index.files)
            if Path(rel).suffix.lower() in documentation_suffixes
            or Path(rel).name.lower() in {"readme", "readme.md"}
        ]
        documentation_files = all_documentation_files[:MAX_DOCUMENTATION_SEARCH_FILES]
        results: list[dict] = []
        truncated = len(all_documentation_files) > len(documentation_files)
        files_scanned = 0
        for rel in documentation_files:
            target = self._confine(rel)
            try:
                text, file_truncated = _read_bounded_text(target, MAX_DOCUMENT_FILE_CHARS)
            except OSError as exc:
                raise AgentLoopError(f"unable to read documentation file {rel!r}: {exc}") from exc
            files_scanned += 1
            if file_truncated:
                truncated = True
            for line_number, line in enumerate(text.splitlines(), start=1):
                if query.casefold() not in line.casefold():
                    continue
                if len(results) >= MAX_DOCUMENTATION_SEARCH_RESULTS:
                    truncated = True
                    break
                results.append({
                    "file": rel,
                    "line": line_number,
                    "text": line.strip()[:MAX_DOCUMENTATION_SNIPPET_CHARS],
                })
            if len(results) >= MAX_DOCUMENTATION_SEARCH_RESULTS:
                break

        return {
            "query": query,
            "results": results,
            "files_scanned": files_scanned,
            "truncated": truncated,
        }

    def _tool_inspect_dependencies(self, args: dict) -> dict:
        package = args.get("package")
        if package is not None:
            if not isinstance(package, str) or not package.strip():
                raise AgentLoopError("package must be a non-empty string when supplied")
            if len(package) > 200:
                raise AgentLoopError("package exceeds 200 characters")
            package = package.strip()

        def normalize_name(name: str) -> str:
            return re.sub(r"[-_.]+", "-", name).casefold()

        package_filter = normalize_name(package) if package else None
        dependencies: list[dict] = []
        unresolved: list[dict] = []
        manifests: list[dict] = []
        unsupported: list[dict] = []
        dependency_count = 0
        truncated = False

        def add_dependency(name: str, requirement: str, source: str, group: str) -> None:
            nonlocal dependency_count, truncated
            normalized = normalize_name(name)
            if package_filter and normalized != package_filter:
                return
            if len(name) > 100:
                add_unresolved(source, 0, "dependency name exceeds 100 characters")
                return
            dependency_count += 1
            if len(dependencies) >= MAX_DEPENDENCY_RESULTS:
                truncated = True
                return
            clipped_requirement = requirement[:MAX_DEPENDENCY_RESULT_CHARS]
            requirement_truncated = len(requirement) > len(clipped_requirement)
            truncated = truncated or requirement_truncated
            dependencies.append({
                "name": name,
                "requirement": clipped_requirement,
                "requirement_truncated": requirement_truncated,
                "source": source,
                "group": group[:100],
            })

        def add_unresolved(source: str, line: int, text: str) -> None:
            nonlocal truncated
            if len(unresolved) >= MAX_UNRESOLVED_DEPENDENCY_ENTRIES:
                truncated = True
                return
            unresolved.append({
                "file": source,
                "line": line,
                "text": text[:MAX_DEPENDENCY_RESULT_CHARS],
            })

        def read_manifest(rel: str) -> str:
            target = self._confine(rel)
            if not target.is_file():
                raise AgentLoopError(f"dependency manifest is not a file: {rel}")
            try:
                with target.open("rb") as stream:
                    content = stream.read(MAX_DEPENDENCY_MANIFEST_BYTES + 1)
            except OSError as exc:
                raise AgentLoopError(f"unable to read dependency manifest {rel!r}: {exc}") from exc
            if len(content) > MAX_DEPENDENCY_MANIFEST_BYTES:
                raise AgentLoopError(
                    f"dependency manifest exceeds {MAX_DEPENDENCY_MANIFEST_BYTES} bytes: {rel}"
                )
            try:
                return content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise AgentLoopError(f"dependency manifest is not UTF-8: {rel}") from exc

        candidate_files: list[tuple[str, str]] = []
        for name, manifest_format in (
            ("pyproject.toml", "pep621"),
            ("package.json", "npm"),
        ):
            target = self.workspace / name
            if target.exists():
                candidate_files.append((name, manifest_format))
        requirement_files = sorted(
            path.name for path in self.workspace.glob("requirements*.txt")
            if path.exists()
        )
        candidate_files.extend((name, "requirements") for name in requirement_files)
        if len(candidate_files) > MAX_DEPENDENCY_MANIFEST_FILES:
            truncated = True
            candidate_files = candidate_files[:MAX_DEPENDENCY_MANIFEST_FILES]

        for rel, manifest_format in candidate_files:
            text = read_manifest(rel)
            if manifest_format == "pep621":
                try:
                    document = tomllib.loads(text)
                except (tomllib.TOMLDecodeError, RecursionError) as exc:
                    raise AgentLoopError(f"invalid pyproject.toml: {exc}") from exc
                project = document.get("project")
                if not isinstance(project, dict):
                    unsupported.append({
                        "path": rel,
                        "reason": "only PEP 621 [project] dependencies are supported",
                    })
                    continue
                runtime = project.get("dependencies", [])
                if not isinstance(runtime, list) or not all(isinstance(item, str) for item in runtime):
                    raise AgentLoopError("pyproject.toml project.dependencies must be a string array")
                optional = project.get("optional-dependencies", {})
                if not isinstance(optional, dict):
                    raise AgentLoopError("pyproject.toml project.optional-dependencies must be a table")
                dynamic = project.get("dynamic", [])
                if not isinstance(dynamic, list) or not all(isinstance(item, str) for item in dynamic):
                    raise AgentLoopError("pyproject.toml project.dynamic must be a string array")
                if "dependencies" in dynamic and runtime:
                    raise AgentLoopError(
                        "pyproject.toml cannot declare static and dynamic dependencies together"
                    )
                if "dependencies" in dynamic:
                    add_unresolved(rel, 0, "runtime dependencies are declared dynamically")
                if "optional-dependencies" in dynamic:
                    add_unresolved(rel, 0, "optional dependencies are declared dynamically")
                manifests.append({"path": rel, "format": manifest_format})
                for requirement in runtime:
                    match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
                    if match:
                        add_dependency(match.group(1), requirement, rel, "runtime")
                    else:
                        add_unresolved(rel, 0, requirement)
                for group, requirements in sorted(optional.items()):
                    if not isinstance(group, str) or not isinstance(requirements, list) or not all(
                        isinstance(item, str) for item in requirements
                    ):
                        raise AgentLoopError(
                            "pyproject.toml optional dependency groups must be string arrays"
                        )
                    for requirement in requirements:
                        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
                        if match:
                            add_dependency(match.group(1), requirement, rel, group)
                        else:
                            add_unresolved(rel, 0, requirement)
            elif manifest_format == "npm":
                try:
                    document = json.loads(text)
                except (json.JSONDecodeError, RecursionError) as exc:
                    raise AgentLoopError(f"invalid package.json: {exc}") from exc
                if not isinstance(document, dict):
                    raise AgentLoopError("package.json must contain a JSON object")
                sections = (
                    ("dependencies", "runtime"),
                    ("devDependencies", "development"),
                    ("optionalDependencies", "optional"),
                    ("peerDependencies", "peer"),
                )
                validated_sections: list[tuple[str, dict]] = []
                for key, group in sections:
                    section = document.get(key, {})
                    if not isinstance(section, dict) or not all(
                        isinstance(name, str) and isinstance(version, str)
                        for name, version in section.items()
                    ):
                        raise AgentLoopError(f"package.json {key} must map package names to strings")
                    validated_sections.append((group, section))
                manifests.append({"path": rel, "format": manifest_format})
                for group, section in validated_sections:
                    for name, version in sorted(section.items()):
                        add_dependency(name, f"{name}@{version}", rel, group)
            else:
                group_match = re.fullmatch(r"requirements(?:-(.+))?\.txt", rel, re.IGNORECASE)
                group = group_match.group(1) if group_match and group_match.group(1) else "runtime"
                manifests.append({"path": rel, "format": manifest_format})
                for line_number, raw_line in enumerate(text.splitlines(), start=1):
                    requirement = re.split(r"\s+#", raw_line, maxsplit=1)[0].strip()
                    if not requirement or requirement.startswith("#"):
                        continue
                    if requirement.startswith("-"):
                        add_unresolved(rel, line_number, requirement)
                        continue
                    if (
                        requirement.startswith((".", "/", "\\"))
                        or re.match(r"^[A-Za-z]:[\\/]", requirement)
                        or re.match(
                            r"^(?:(?:https?|ftp|file):|(?:git|hg|svn|bzr)\+)",
                            requirement,
                            re.IGNORECASE,
                        )
                    ):
                        add_unresolved(rel, line_number, requirement)
                        continue
                    match = re.match(
                        r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?\s*(.*)",
                        requirement,
                    )
                    if match:
                        add_dependency(match.group(1), requirement, rel, group)
                    else:
                        add_unresolved(rel, line_number, requirement)

        unsupported_manifest_names = (
            "pom.xml", "build.gradle", "build.gradle.kts", "Cargo.toml",
            "go.mod", "Gemfile", "composer.json",
        )
        for name in unsupported_manifest_names:
            target = self.workspace / name
            if target.exists() and target.is_file():
                unsupported.append({"path": name, "reason": "manifest format is not supported"})

        if not manifests:
            unsupported_names = ", ".join(item["path"] for item in unsupported)
            detail = f" Detected unsupported manifests: {unsupported_names}." if unsupported_names else ""
            raise AgentLoopError(
                "no supported dependency manifests found (PEP 621 pyproject.toml, "
                f"package.json, or requirements*.txt).{detail}"
            )
        result = {
            "package": package,
            "dependencies": dependencies,
            "dependency_count": dependency_count,
            "manifests": manifests,
            "unsupported_manifests": unsupported,
            "unresolved_entries": unresolved,
            "truncated": truncated,
        }
        while len(json.dumps(result)) > MAX_TOOL_RESULT_CHARS:
            for key in (
                "dependencies",
                "unresolved_entries",
                "manifests",
                "unsupported_manifests",
            ):
                if result[key]:
                    result[key].pop()
                    result["truncated"] = True
                    break
            else:
                raise AgentLoopError("dependency inspection metadata exceeds the output limit")
        return result

    def _tool_get_file_metadata(self, args: dict) -> dict:
        rel_path = args.get("path")
        if not isinstance(rel_path, str) or not rel_path.strip():
            raise AgentLoopError("path must be a non-empty string")
        target = self._confine(rel_path)
        if not target.is_file():
            raise AgentLoopError(f"not a file: {rel_path!r}")
        return {
            "path": target.relative_to(self.workspace).as_posix(),
            "size_bytes": target.stat().st_size,
            "extension": target.suffix,
        }

    def _tool_detect_project_type(self, args: dict) -> dict:
        rel_path = args.get("path", "")
        if not isinstance(rel_path, str):
            raise AgentLoopError("path must be a string")
        directory = self._confine(rel_path) if rel_path.strip() else self.workspace
        if not directory.is_dir():
            raise AgentLoopError(f"not a directory: {rel_path!r}")

        names = {
            entry.name
            for entry in directory.iterdir()
            if not entry.is_symlink() and entry.is_file()
        }
        marker_types = {
            "pyproject.toml": "python",
            "setup.py": "python",
            "setup.cfg": "python",
            "requirements.txt": "python",
            "package.json": "javascript",
            "pom.xml": "java",
            "build.gradle": "java",
            "build.gradle.kts": "java",
            "go.mod": "go",
            "Cargo.toml": "rust",
            "Gemfile": "ruby",
            "composer.json": "php",
        }
        manifests = sorted(name for name in marker_types if name in names)
        project_types = {marker_types[name] for name in manifests}
        manifests.extend(sorted(
            name for name in names
            if name.endswith((".sln", ".csproj"))
        ))
        if any(name.endswith((".sln", ".csproj")) for name in manifests):
            project_types.add("dotnet")
        return {
            "path": rel_path.strip() or ".",
            "project_types": sorted(project_types) or ["unknown"],
            "manifests": manifests,
        }

    def _tool_get_execution_capabilities(self, args: dict) -> dict:
        if args:
            raise AgentLoopError("get_execution_capabilities does not accept arguments")
        return isolation_status()

    def _tool_create_file(self, args: dict) -> dict:
        rel = str(args.get("path") or "").strip()
        if not rel:
            raise AgentLoopError("path is required")
        target = self._confine_mutation(rel)
        if target.exists():
            raise AgentLoopError("create_file refuses existing files")
        return self._tool_write_file(args)

    def _tool_delete_file(self, args: dict) -> dict:
        if not self.allow_file_writes or not self.permissions.allow_file_writes:
            raise AgentLoopError("delete_file is disabled (allow_file_writes=False)")
        rel = str(args.get("path") or "").strip()
        if not rel:
            raise AgentLoopError("path is required")
        target = self._confine_mutation(rel)
        if not target.is_file():
            raise AgentLoopError("target is not a regular file")
        original_bytes = target.read_bytes()
        if b"\x00" in original_bytes:
            raise AgentLoopError("refusing binary file deletion")
        original = original_bytes.decode("utf-8")
        original_sha256 = hashlib.sha256(original_bytes).hexdigest()
        self._write_snapshots.setdefault(target, original)
        self._persist_snapshot(target, original, original_sha256)
        try:
            self.snapshot_store.capture_before_write(self._snapshot_task_id, target)
        except SnapshotError as exc:
            raise AgentLoopError(str(exc))
        target.unlink()
        try:
            self.snapshot_store.record_successful_delete(self._snapshot_task_id, target)
        except SnapshotError as exc:
            raise AgentLoopError(str(exc))
        return {"path": rel, "deleted": True}

    def _tool_find_symbol(self, args: dict) -> dict:
        name = str(args.get("name") or "").strip()
        if not name:
            raise AgentLoopError("name is required")
        assert self.index is not None
        symbols = self.index.symbols_named(name)
        return {
            "name": name,
            "symbols": [
                {
                    "name": symbol.name,
                    "kind": symbol.kind,
                    "file": symbol.file,
                    "line": symbol.line,
                    "signature": symbol.signature,
                }
                for symbol in symbols[:100]
            ],
        }

    def _tool_rollback_file(self, args: dict) -> dict:
        if not self.permissions.allow_file_writes:
            raise AgentLoopError("rollback_file is disabled (allow_file_writes=False)")
        rel = str(args.get("path") or "").strip()
        if not rel:
            raise AgentLoopError("path is required")
        target = self._confine_mutation(rel)
        try:
            self.snapshot_store.rollback_file(self._snapshot_task_id, target)
        except SnapshotError as exc:
            raise AgentLoopError(str(exc))
        self._write_snapshots.pop(target, None)
        return {"path": rel, "rolled_back": True}

    def _run_git_read(self, *args: str) -> tuple[str, bool]:
        result = self.git_runner.run(["git", *args], network=False)
        if result.timed_out:
            raise AgentLoopError("git inspection timed out after 10 seconds")
        if result.exit_code != 0:
            details = result.stderr.strip()[:500] or "no error details"
            raise AgentLoopError(f"git command failed ({result.exit_code}): {details}")
        return result.stdout, result.truncated

    @staticmethod
    def _bounded_git_output(text: str, limit: int, runner_truncated: bool) -> tuple[str, bool]:
        truncated = runner_truncated or len(text) > limit
        return text[:limit], truncated

    def _tool_git_status(self, args: dict) -> dict:
        if args:
            raise AgentLoopError("git_status does not accept arguments")
        output, runner_truncated = self._run_git_read(
            "-c", "core.fsmonitor=false", "--no-pager", "status",
            "--porcelain=v1", "--branch", "--untracked-files=normal",
        )
        output, truncated = self._bounded_git_output(
            output, MAX_GIT_STATUS_CHARS, runner_truncated,
        )
        lines = output.splitlines()
        branch_status = lines[0] if lines and lines[0].startswith("## ") else ""
        entries = lines[1:] if branch_status else lines
        if len(entries) > MAX_GIT_LIST_ENTRIES:
            entries = entries[:MAX_GIT_LIST_ENTRIES]
            truncated = True
        return {
            "branch_status": branch_status,
            "entries": entries,
            "dirty": bool(entries) or truncated,
            "truncated": truncated,
        }

    def _tool_git_diff(self, args: dict) -> dict:
        if args:
            raise AgentLoopError("git_diff does not accept arguments")
        output, runner_truncated = self._run_git_read(
            "--no-pager", "diff", "HEAD", "--no-ext-diff", "--no-color",
            "--no-textconv", "--unified=3", "--",
        )
        diff, truncated = self._bounded_git_output(
            output, MAX_GIT_DIFF_CHARS, runner_truncated,
        )
        return {"diff": diff, "truncated": truncated}

    def _tool_git_log(self, args: dict) -> dict:
        if args:
            raise AgentLoopError("git_log does not accept arguments")
        output, runner_truncated = self._run_git_read(
            "--no-pager", "log", "--no-color", "--no-show-signature", "--date=short",
            "--format=%h %ad %s", "-n", "20",
        )
        output, truncated = self._bounded_git_output(
            output, MAX_GIT_LOG_CHARS, runner_truncated,
        )
        commits = output.splitlines()
        if len(commits) > MAX_GIT_LIST_ENTRIES:
            commits = commits[:MAX_GIT_LIST_ENTRIES]
            truncated = True
        return {"commits": commits, "truncated": truncated}

    def _tool_git_branch(self, args: dict) -> dict:
        if args:
            raise AgentLoopError("git_branch does not accept arguments")
        output, runner_truncated = self._run_git_read(
            "--no-pager", "branch", "--no-color", "--list",
            "--format=%(HEAD) %(refname:short)",
        )
        output, truncated = self._bounded_git_output(
            output, MAX_GIT_BRANCH_CHARS, runner_truncated,
        )
        branches = output.splitlines()
        if len(branches) > MAX_GIT_LIST_ENTRIES:
            branches = branches[:MAX_GIT_LIST_ENTRIES]
            truncated = True
        return {"branches": branches, "truncated": truncated}

    def _tool_run_command(self, args: dict) -> dict:
        if not self.permissions.allow_commands:
            raise AgentLoopError("run_command is disabled (allow_commands=False)")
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
            if self.stop_check and self.stop_check():
                return AgentResult(content="engineering execution stopped by operator", finished=False,
                                   steps=step - 1, tool_log=tool_log, messages=transcript)
            result = chat_completion_tools(
                profile, transcript, _provider_tools(self.allowed_tools, self.permissions), transport=transport,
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
        f"{Path(workspace).resolve()}. Use only the tools included in this "
        "request; availability is constrained by specialist role and task "
        "permissions. Use read/search tools to inspect before editing, "
        "run_command (allowlisted argv, no shell) to execute tests, and "
        "write tools only when available and required. "
        "Base every claim on tool output; when tests fail, diagnose from "
        "their output instead of guessing. Before finishing, use get_diff "
        "to review changed files and rollback_file only for an intentional revert.")


__all__ = ["CODING_TOOLS", "AgentLoopError", "AgentResult", "CodingAgentLoop",
           "available_coding_tool_ids", "coding_system_prompt"]
