"""
PatchEngine – robust, context‑checked patch application with safety guarantees.

Features:
* Applies unified diffs only after validating context lines.
* Rejects patches that don't match current file contents.
* Supports dry‑run mode for preview.
* Emits detailed per‑hunk diagnostics on failure.
* Integrates with the sandbox policy (no shell, no symlink escape).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

from mordecai.engineering.sandbox import ExecutionPolicy, SandboxRunner


@dataclass
class PatchHunk:
    """Single hunk from a unified diff."""
    old_start: int
    old_len: int
    new_start: int
    new_len: int
    lines: List[str]  # raw hunk lines including +/-/context


@dataclass
class PatchResult:
    """Result of applying a patch."""
    applied: bool
    file_path: Path
    hunks_applied: int
    hunks_failed: int
    errors: List[str] = field(default_factory=list)


class PatchEngine:
    """Apply unified diffs safely within the workspace."""

    def __init__(self, sandbox: SandboxRunner, policy: ExecutionPolicy) -> None:
        self.sandbox = sandbox
        self.policy = policy

    def apply_patch(self, patch_text: str, *, dry_run: bool = False) -> List[PatchResult]:
        """Parse, validate and atomically apply one or more unified-diff sections."""
        if not isinstance(patch_text, str) or not patch_text.strip():
            raise ValueError("patch_text must be a non-empty unified diff")

        sections = self._parse_sections(patch_text)
        if not sections:
            raise ValueError("patch contains no file sections")

        plans: list[tuple[Path, bytes | None, bytes | None, list[str]]] = []
        results: list[PatchResult] = []
        for old_header, new_header, hunks in sections:
            rel_path = self._target_path(old_header, new_header)
            candidate = (self.policy.workspace / rel_path).resolve(strict=False)
            workspace = self.policy.workspace.resolve()
            if workspace not in candidate.parents and candidate != workspace:
                results.append(PatchResult(False, candidate, 0, len(hunks), ["path escapes workspace"]))
                continue
            if candidate.is_symlink():
                results.append(PatchResult(False, candidate, 0, len(hunks), ["refusing symlink target"]))
                continue

            deletion = new_header.strip() == "/dev/null"
            creation = old_header.strip() == "/dev/null"
            if candidate.exists() and not candidate.is_file():
                results.append(PatchResult(False, candidate, 0, len(hunks), ["path is not a regular file"]))
                continue

            original_bytes = candidate.read_bytes() if candidate.exists() else None
            if original_bytes is not None and b"\x00" in original_bytes:
                results.append(PatchResult(False, candidate, 0, len(hunks), ["binary patch target rejected"]))
                continue

            validation_errors: list[str] = []
            try:
                original_text = original_bytes.decode("utf-8") if original_bytes is not None else ""
            except UnicodeDecodeError:
                validation_errors.append("target is not UTF-8 text")
                original_text = ""

            if validation_errors:
                results.append(PatchResult(False, candidate, 0, len(hunks), validation_errors))
                continue

            if creation and candidate.exists():
                validation_errors.append("new file already exists")
            if deletion and not candidate.exists():
                validation_errors.append("deleted file does not exist")
            if not creation and not deletion and original_bytes is None:
                validation_errors.append(f"file does not exist: {rel_path}")

            working = original_text.splitlines(keepends=True) if original_bytes is not None else []
            applied_count = 0
            offset = 0
            for index, hunk in enumerate(hunks, start=1):
                valid, error = self._validate_hunk(hunk)
                if not valid:
                    validation_errors.append(f"Hunk {index}: {error}")
                    continue
                start = hunk.old_start - 1 + offset
                if hunk.old_len == 0:
                    start = hunk.old_start + offset
                raw_old_lines, raw_new_lines = self._hunk_lines(hunk)
                newline = "\r\n" if "\r\n" in original_text else "\n"
                old_lines = [line + newline for line in raw_old_lines]
                new_lines = [line + newline for line in raw_new_lines]
                end = start + len(old_lines)
                if start < 0 or end > len(working):
                    validation_errors.append(f"Hunk {index}: hunk range out of bounds")
                    continue
                if working[start:end] != old_lines:
                    validation_errors.append(f"Hunk {index}: context mismatch")
                    continue
                working[start:end] = new_lines
                offset += len(new_lines) - len(old_lines)
                applied_count += 1

            if validation_errors:
                results.append(PatchResult(False, candidate, applied_count, len(hunks), validation_errors))
                continue

            if deletion:
                resulting_bytes = None
            else:
                resulting_text = "".join(working)
                resulting_bytes = resulting_text.encode("utf-8")
            plans.append((candidate, original_bytes, resulting_bytes, hunks and [] or []))
            results.append(PatchResult(True, candidate, applied_count, 0, []))

        if len(results) != len(sections) or any(not result.applied for result in results):
            return results
        if dry_run:
            return results

        replaced: list[tuple[Path, bytes | None]] = []
        staged: list[tuple[Path, bytes | None, Path | None]] = []
        try:
            for candidate, original_bytes, resulting_bytes, _ in plans:
                tmp: Path | None = None
                if resulting_bytes is not None:
                    candidate.parent.mkdir(parents=True, exist_ok=True)
                    tmp = candidate.with_name(candidate.name + ".mordecai.patch.tmp")
                    tmp.write_bytes(resulting_bytes)
                    staged.append((candidate, original_bytes, tmp))
                else:
                    staged.append((candidate, original_bytes, None))
            for candidate, original_bytes, tmp in staged:
                if tmp is not None:
                    tmp.replace(candidate)
                elif candidate.exists():
                    candidate.unlink()
                replaced.append((candidate, original_bytes))
        except OSError as exc:
            for candidate, original_bytes in reversed(replaced):
                try:
                    if original_bytes is None:
                        candidate.unlink(missing_ok=True)
                    else:
                        candidate.write_bytes(original_bytes)
                except OSError:
                    pass
            for _, _, tmp in staged:
                if tmp is not None:
                    tmp.unlink(missing_ok=True)
            raise ValueError(f"atomic patch application failed: {exc}")
        return results

    def preview_patch(self, patch_text: str) -> str:
        """Return a human‑readable preview of what the patch would change."""
        preview = []
        for line in patch_text.splitlines(keepends=True):
            if line.startswith("--- "):
                preview.append(f"File: {line[4:].strip()}")
            elif line.startswith("@@ "):
                preview.append(f"  Hunk: {line.strip()}")
            elif line.startswith("-"):
                preview.append(f"  - {line[1:].rstrip()}")
            elif line.startswith("+"):
                preview.append(f"  + {line[1:].rstrip()}")
            elif line.startswith(" "):
                preview.append(f"    {line[1:].rstrip()}")
        return "\n".join(preview)

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _parse_hunk(header: str) -> PatchHunk:
        """Parse '@@ -old_start,old_len +new_start,new_len @@' line."""
        match = re.match(r"@@ -(\d+),?(\d*) \+(\d+),?(\d*) @@", header)
        if not match:
            raise ValueError(f"Invalid hunk header: {header}")
        old_start = int(match.group(1))
        old_len = int(match.group(2)) if match.group(2) else 1
        new_start = int(match.group(3))
        new_len = int(match.group(4)) if match.group(4) else 1
        return PatchHunk(
            old_start=old_start,
            old_len=old_len,
            new_start=new_start,
            new_len=new_len,
            lines=[],
        )

    def _parse_sections(self, patch_text: str) -> list[tuple[str, str, list[PatchHunk]]]:
        sections: list[tuple[str, str, list[PatchHunk]]] = []
        old_header: str | None = None
        new_header: str | None = None
        hunks: list[PatchHunk] = []
        current: PatchHunk | None = None
        for raw_line in patch_text.splitlines(keepends=True):
            if raw_line.startswith("--- "):
                if old_header is not None and new_header is not None:
                    if current is not None:
                        hunks.append(current)
                        current = None
                    sections.append((old_header, new_header, hunks))
                old_header = raw_line[4:].strip().split("\t", 1)[0]
                new_header = None
                hunks = []
            elif raw_line.startswith("+++ "):
                if old_header is None:
                    raise ValueError("patch file header has +++ before ---")
                new_header = raw_line[4:].strip().split("\t", 1)[0]
            elif raw_line.startswith("@@ "):
                if old_header is None or new_header is None:
                    raise ValueError("patch hunk found outside a file section")
                if current is not None:
                    hunks.append(current)
                current = self._parse_hunk(raw_line)
            elif current is not None:
                if raw_line.startswith((" ", "-", "+", "\\")):
                    current.lines.append(raw_line)
        if old_header is not None:
            if new_header is None:
                raise ValueError("patch file section missing +++ header")
            if current is not None:
                hunks.append(current)
            sections.append((old_header, new_header, hunks))
        return sections

    @staticmethod
    def _target_path(old_header: str, new_header: str) -> str:
        target = new_header if new_header != "/dev/null" else old_header
        target = target.strip()
        if target.startswith("a/"):
            target = target[2:].strip()
        if target.startswith("b/"):
            target = target[2:].strip()
        if not target or target == "/dev/null":
            raise ValueError("patch has no target file path")
        if re.match(r"^[A-Za-z]:[\\/]", target) or target.startswith("/"):
            raise ValueError("absolute patch paths are rejected")
        if ".." in Path(target).parts:
            raise ValueError("patch path traversal is rejected")
        return target

    @staticmethod
    def _validate_hunk(hunk: PatchHunk) -> tuple[bool, str]:
        old_lines, new_lines = PatchEngine._hunk_lines(hunk)
        if len(old_lines) != hunk.old_len:
            return False, f"old line count mismatch: declared {hunk.old_len}, found {len(old_lines)}"
        if len(new_lines) != hunk.new_len:
            return False, f"new line count mismatch: declared {hunk.new_len}, found {len(new_lines)}"
        return True, ""

    @staticmethod
    def _hunk_lines(hunk: PatchHunk) -> tuple[list[str], list[str]]:
        old_lines: list[str] = []
        new_lines: list[str] = []
        for raw in hunk.lines:
            if raw.startswith("\\"):
                continue
            prefix = raw[:1]
            text = (raw[1:] if len(raw) > 1 else "").rstrip("\r\n")
            if prefix in (" ", "-"):
                old_lines.append(text)
            if prefix in (" ", "+"):
                new_lines.append(text)
        return old_lines, new_lines

    def _apply_file(self, rel_path: str, hunks: List[PatchHunk], dry_run: bool) -> PatchResult:
        candidate = (self.policy.workspace / rel_path).resolve()
        workspace = self.policy.workspace.resolve()
        if workspace not in candidate.parents and candidate != workspace:
            return PatchResult(False, candidate, 0, len(hunks), ["path escapes workspace"])

        if not candidate.exists():
            if any(hunk.lines for hunk in hunks) and all(
                line.startswith("+") or line.startswith("\\") or line.startswith(" ")
                for hunk in hunks for line in hunk.lines
            ):
                original: list[str] = []
            else:
                return PatchResult(False, candidate, 0, len(hunks), [f"File {rel_path} does not exist"])
        else:
            if candidate.is_symlink():
                return PatchResult(False, candidate, 0, len(hunks), ["refusing symlink target"])
            if not candidate.is_file():
                return PatchResult(False, candidate, 0, len(hunks), ["path is not a regular file"])
            raw = candidate.read_text(encoding="utf-8")
            newline = "\r\n" if "\r\n" in raw else "\n"
            original = raw.splitlines(keepends=True)

        working = list(original)
        offset = 0
        applied_count = 0
        errors: list[str] = []

        for i, hunk in enumerate(hunks, start=1):
            success, err = self._apply_hunk(candidate, working, hunk, offset)
            if not success:
                errors.append(f"Hunk {i}: {err}")
                continue
            replacement, consumed = self._hunk_replacement(hunk)
            start = hunk.old_start - 1 + offset
            end = start + consumed
            if start < 0 or start > len(working) or end < start or end > len(working):
                errors.append(f"Hunk {i}: hunk range out of bounds")
                continue
            working[start:end] = replacement
            offset += len(replacement) - consumed
            applied_count += 1

        if errors:
            return PatchResult(False, candidate, applied_count, len(errors), errors)

        if not dry_run:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            result_text = "".join(working)
            tmp = candidate.with_name(candidate.name + ".mordecai.patch.tmp")
            tmp.write_text(result_text, encoding="utf-8", newline="")
            tmp.replace(candidate)

        return PatchResult(True, candidate, applied_count, 0, [])

    def _apply_hunk(self, file_path: Path, lines: List[str], hunk: PatchHunk, offset: int) -> Tuple[bool, str]:
        start = hunk.old_start - 1 + offset
        cursor = start
        old_parts: list[str] = []

        for raw in hunk.lines:
            if raw.startswith("\\ No newline at end of file"):
                continue
            prefix = raw[:1]
            text = raw[1:]
            if prefix == " ":
                if cursor >= len(lines) or lines[cursor].rstrip("\r\n") != text.rstrip("\r\n"):
                    return False, f"context mismatch at line {cursor + 1}"
                cursor += 1
                old_parts.append(text)
            elif prefix == "-":
                if cursor >= len(lines) or lines[cursor].rstrip("\r\n") != text.rstrip("\r\n"):
                    return False, f"removed line mismatch at line {cursor + 1}"
                cursor += 1
                old_parts.append(text)

        if start < 0:
            return False, "hunk starts before line 1"
        if cursor > len(lines):
            return False, "hunk range out of bounds"
        return True, ""

    @staticmethod
    def _hunk_replacement(hunk: PatchHunk) -> tuple[list[str], int]:
        replacement: list[str] = []
        consumed = 0
        for raw in hunk.lines:
            if raw.startswith("\\ No newline at end of file"):
                continue
            prefix = raw[:1]
            text = raw[1:] or ""
            if prefix == " ":
                replacement.append(text)
                consumed += 1
            elif prefix == "-":
                consumed += 1
            elif prefix == "+":
                replacement.append(text)
        return replacement, consumed


if __name__ == "__main__":
    # Quick self‑test
    from mordecai.engineering.sandbox import ExecutionPolicy, SandboxRunner
    policy = ExecutionPolicy(allowlist=["echo"])
    sandbox = SandboxRunner(workspace=Path("."), policy=policy)
    engine = PatchEngine(sandbox, policy)

    patch = """--- a/test.txt
+++ b/test.txt
@@ -1,2 +1,2 @@
-hello
+world
 """
    res = engine.apply_patch(patch, dry_run=True)
    print(res)
