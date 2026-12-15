from __future__ import annotations

import difflib
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from mordecai.config import Settings
from mordecai.engineering.sandbox import ExecutionPolicy, SandboxDenied, SandboxRunner
from mordecai.models import (
    ImprovementBackupRecord, ImprovementCandidate, ImprovementFileChange,
    ImprovementRequest, RuntimeEvent,
)
from mordecai.policy import PolicyEngine
from mordecai.store import StateStore


class SelfImprovementManager:
    IGNORE_NAMES = (
        ".git",
        ".mordecai",
        ".pytest_cache",
        ".venv",
        "__pycache__",
        "*.egg-info",
        "*.pyc",
    )

    def __init__(self, settings: Settings, policy: PolicyEngine, store: StateStore) -> None:
        self.settings = settings
        self.policy = policy
        self.store = store

    def create_candidate(self, request: ImprovementRequest) -> ImprovementCandidate:
        file_decision = self.policy.validate_file_changes(request.changes)
        content_decision = self.policy.validate_change_content(request.changes)
        blocked = [] if file_decision.allowed else [
            change.path.replace("\\", "/") for change in request.changes
        ]
        diff_filters_blocked = [] if content_decision.allowed else content_decision.reason.split(": ", 1)[-1].split(", ")
        candidate_id = datetime.now(UTC).strftime("%Y%m%d%H%M%S") + "-" + uuid4().hex[:8]
        candidate_root = self.settings.state_dir / "candidates" / candidate_id
        candidate_root.mkdir(parents=True, exist_ok=True)
        candidate_workspace = self._prepare_candidate_workspace(candidate_root) if file_decision.allowed and content_decision.allowed else None
        diff_preview: dict[str, str] = {}
        files: list[str] = []
        if candidate_workspace is not None:
            for change in request.changes:
                relative_path = self.policy.workspace_relative_path(change.path)
                target_path = self.policy.resolve_workspace_path(change.path)
                files.append(relative_path)
                original = target_path.read_text(encoding="utf-8") if target_path.exists() else ""
                preview = "".join(
                    difflib.unified_diff(
                        original.splitlines(keepends=True),
                        change.content.splitlines(keepends=True),
                        fromfile=f"a/{relative_path}",
                        tofile=f"b/{relative_path}",
                    )
                )
                diff_preview[relative_path] = preview
                sandbox_path = candidate_workspace / Path(relative_path)
                sandbox_path.parent.mkdir(parents=True, exist_ok=True)
                sandbox_path.write_text(change.content, encoding="utf-8")
        else:
            files = [change.path.replace("\\", "/") for change in request.changes]
            diff_preview = {path: "" for path in files}
        tests_passed = None
        test_output = "Not run"
        if request.run_tests and file_decision.allowed and content_decision.allowed:
            tests_passed, test_output = self._run_tests(candidate_workspace)
        candidate = ImprovementCandidate(
            candidate_id=candidate_id,
            description=request.description,
            created_at=datetime.now(UTC),
            files=files,
            protected_paths_blocked=blocked,
            diff_filters_blocked=diff_filters_blocked,
            tests_passed=tests_passed,
            test_output=test_output,
            diff_preview=diff_preview,
            applied=False,
        )
        self.store.save_candidate(candidate)
        self.store.append_event(RuntimeEvent(category="improvement", detail=f"Candidate created: {candidate_id}"))
        if (request.auto_apply or self.settings.auto_apply_improvements) and candidate.tests_passed and not candidate.protected_paths_blocked and not candidate.diff_filters_blocked:
            self.apply_candidate(candidate_id)
            candidate.applied = True
            self.store.save_candidate(candidate)
        return candidate

    def apply_candidate(self, candidate_id: str) -> ImprovementCandidate:
        candidate = self._get_candidate(candidate_id)
        if candidate.applied:
            raise RuntimeError("Candidate is already applied")
        if candidate.protected_paths_blocked:
            raise PermissionError("Candidate touches protected paths")
        if candidate.diff_filters_blocked:
            raise PermissionError("Candidate diff blocked by policy filters")
        if candidate.tests_passed is False:
            raise RuntimeError("Candidate tests failed")
        if candidate.tests_passed is not True:
            raise RuntimeError("Candidate tests must pass before apply")
        candidate_root = self.settings.state_dir / "candidates" / candidate_id
        candidate_workspace = candidate_root / "workspace"
        backup_root = self.settings.state_dir / "backups" / candidate_id
        staged_changes: list[tuple[str, Path, str]] = []
        for relative_path in candidate.files:
            try:
                live_path = self.policy.resolve_workspace_path(relative_path)
            except ValueError as exc:
                raise PermissionError(f"Candidate path is outside the workspace: {relative_path}") from exc
            normalized = self.policy.workspace_relative_path(relative_path)
            sandbox_path = (candidate_workspace / normalized).resolve()
            if candidate_workspace.resolve() not in sandbox_path.parents:
                raise PermissionError(f"Candidate staging path escapes its workspace: {relative_path}")
            if not sandbox_path.is_file():
                raise FileNotFoundError(f"Candidate file is missing: {relative_path}")
            staged_changes.append((normalized, live_path, sandbox_path.read_text(encoding="utf-8")))
        changes = [
            ImprovementFileChange(path=relative, content=content)
            for relative, _, content in staged_changes
        ]
        file_decision = self.policy.validate_file_changes(changes)
        content_decision = self.policy.validate_change_content(changes)
        if not file_decision.allowed or not content_decision.allowed:
            raise PermissionError(
                file_decision.reason if not file_decision.allowed else content_decision.reason
            )
        backup_root.mkdir(parents=True, exist_ok=True)
        created_files = [relative for relative, live_path, _ in staged_changes if not live_path.exists()]
        for relative_path, live_path, _ in staged_changes:
            if live_path.exists():
                backup_path = backup_root / relative_path
                backup_path.parent.mkdir(parents=True, exist_ok=True)
                backup_path.write_text(live_path.read_text(encoding="utf-8"), encoding="utf-8")
        restored_files = [relative for relative, _, _ in staged_changes]
        self.store.save_backup_record(ImprovementBackupRecord(
            candidate_id=candidate_id, files=restored_files, created_files=created_files,
        ))
        candidate.applied = True
        self.store.save_candidate(candidate)
        for _, live_path, content in staged_changes:
            live_path.parent.mkdir(parents=True, exist_ok=True)
            live_path.write_text(content, encoding="utf-8")
        self.store.append_event(RuntimeEvent(category="improvement", detail=f"Candidate applied: {candidate_id}"))
        return candidate

    def list_candidates(self) -> list[ImprovementCandidate]:
        return self.store.read_candidates()

    def list_backups(self) -> list[ImprovementBackupRecord]:
        return self.store.read_backup_records()

    def get_candidate(self, candidate_id: str) -> ImprovementCandidate:
        candidate = self.store.get_candidate(candidate_id)
        if candidate is None:
            raise KeyError(f"Unknown candidate '{candidate_id}'")
        return candidate

    def get_candidate_test_output(self, candidate_id: str) -> dict[str, str | bool | None]:
        candidate = self.get_candidate(candidate_id)
        return {
            "candidate_id": candidate.candidate_id,
            "tests_passed": candidate.tests_passed,
            "test_output": candidate.test_output,
        }

    def rollback_candidate(self, candidate_id: str) -> ImprovementCandidate:
        candidate = self._get_candidate(candidate_id)
        if not candidate.applied:
            raise RuntimeError("Candidate is not applied")
        backup_root = self.settings.state_dir / "backups" / candidate_id
        if not backup_root.exists():
            raise FileNotFoundError(f"No backup exists for candidate '{candidate_id}'")
        changes = [ImprovementFileChange(path=path, content="") for path in candidate.files]
        file_decision = self.policy.validate_file_changes(changes)
        content_decision = self.policy.validate_change_content(changes)
        if not file_decision.allowed or not content_decision.allowed:
            raise PermissionError(
                file_decision.reason if not file_decision.allowed else content_decision.reason
            )
        backup = next(
            (record for record in self.store.read_backup_records() if record.candidate_id == candidate_id),
            None,
        )
        if backup is None or backup.files != candidate.files:
            raise RuntimeError("Candidate files do not match the backup record")
        if backup.created_files is not None and not set(backup.created_files).issubset(backup.files):
            raise RuntimeError("Backup record contains unexpected created files")
        rollback_paths: list[tuple[str, Path, Path]] = []
        for relative_path in candidate.files:
            try:
                live_path = self.policy.resolve_workspace_path(relative_path)
                normalized = self.policy.workspace_relative_path(relative_path)
            except ValueError as exc:
                raise PermissionError(f"Rollback path is outside the workspace: {relative_path}") from exc
            backup_path = (backup_root / normalized).resolve()
            if backup_root.resolve() not in backup_path.parents:
                raise PermissionError(f"Rollback backup path escapes its directory: {relative_path}")
            created = backup.created_files is not None and normalized in backup.created_files
            if not created and not backup_path.is_file():
                raise RuntimeError(f"Candidate backup file is missing: {relative_path}")
            rollback_paths.append((normalized, live_path, backup_path))
        for normalized, live_path, backup_path in rollback_paths:
            if backup.created_files is not None and normalized in backup.created_files:
                if live_path.exists():
                    live_path.unlink()
            else:
                live_path.parent.mkdir(parents=True, exist_ok=True)
                live_path.write_text(backup_path.read_text(encoding="utf-8"), encoding="utf-8")
        candidate.applied = False
        self.store.save_candidate(candidate)
        self.store.append_event(RuntimeEvent(category="improvement", detail=f"Candidate rolled back: {candidate_id}"))
        return candidate

    def _get_candidate(self, candidate_id: str) -> ImprovementCandidate:
        return self.get_candidate(candidate_id)

    def _prepare_candidate_workspace(self, candidate_root: Path) -> Path:
        workspace_copy = candidate_root / "workspace"
        ignore_names = set(self.IGNORE_NAMES)
        workspace_root = self.settings.workspace_dir.resolve()
        for runtime_path in (
            self.settings.data_dir,
            self.settings.state_dir,
            self.settings.log_dir,
            self.settings.cache_dir,
            self.settings.models_dir,
        ):
            try:
                relative_path = runtime_path.resolve().relative_to(workspace_root)
            except ValueError:
                continue
            ignore_names.add(relative_path.parts[0])
        ignore = shutil.ignore_patterns(*sorted(ignore_names))
        shutil.copytree(self.settings.workspace_dir, workspace_copy, dirs_exist_ok=True, ignore=ignore, symlinks=True)
        return workspace_copy

    def _run_tests(self, workspace_dir: Path) -> tuple[bool, str]:
        runner = SandboxRunner(
            ExecutionPolicy(
                workspace=workspace_dir,
                timeout_seconds=30,
                max_stdout_chars=5_000,
                max_stderr_chars=5_000,
                network_allowed=False,
                cpu_seconds=30,
                use_namespace_isolation=True,
                require_strong_isolation=True,
            ),
            audit_path=self.settings.state_dir / "candidate-test-audit.jsonl",
        )
        try:
            capabilities = runner.capabilities()
            if not capabilities.strongly_isolated:
                return False, (
                    "Candidate tests blocked: strong isolation unavailable "
                    f"(backend={capabilities.backend_name}, platform={capabilities.platform})"
                )
            result = runner.run([sys.executable, "-m", "pytest", "-q"], cwd=workspace_dir)
        except SandboxDenied as exc:
            return False, f"Candidate tests blocked: {exc}"
        except (FileNotFoundError, OSError) as exc:
            return False, f"Candidate test execution could not start: {exc}"
        if result.timed_out:
            return False, "Test execution timed out after 30 seconds"
        if result.exit_code == 0:
            return True, result.stdout.strip() or "Tests passed"
        error_detail = (result.stderr or result.stdout or "pytest failed").strip()[:500]
        return False, f"Tests failed (exit code {result.exit_code}): {error_detail}"