"""Mordecai advanced software-engineering subsystem (stdlib-only).

Deliberately dependency-free: every module here must import and test on
the Android/Linux harness toolchain (no pydantic/fastapi required), so the
capabilities work on the phone itself and in CI alike. Optional external
tools (ripgrep, ast-grep, tree-sitter, bubblewrap, ...) are probed at
runtime and degrade gracefully when absent -- never required.
"""

from __future__ import annotations

__all__ = ["__version__"]
__version__ = "0.2.0"
