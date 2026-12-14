"""Centralized task authorization for engineering operations."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TaskPermissions:
    allow_file_reads: bool = True
    allow_file_writes: bool = False
    allow_commands: bool = False
    allow_network: bool = False
    allow_git_write: bool = False
    allow_package_install: bool = False
    allow_deployment: bool = False
    allow_paid_models: bool = False
    require_destructive_approval: bool = True


@dataclass(frozen=True)
class GlobalPermissions:
    allow_file_reads: bool = True
    allow_file_writes: bool = False
    allow_commands: bool = False
    allow_network: bool = False
    allow_git_write: bool = False
    allow_package_install: bool = False
    allow_deployment: bool = False
    allow_paid_models: bool = False


def effective_permissions(global_limits: GlobalPermissions, task: TaskPermissions) -> TaskPermissions:
    """Intersect global limits with task grants. Nothing is escalated here."""
    return TaskPermissions(
        allow_file_reads=global_limits.allow_file_reads and task.allow_file_reads,
        allow_file_writes=global_limits.allow_file_writes and task.allow_file_writes,
        allow_commands=global_limits.allow_commands and task.allow_commands,
        allow_network=global_limits.allow_network and task.allow_network,
        allow_git_write=global_limits.allow_git_write and task.allow_git_write,
        allow_package_install=global_limits.allow_package_install and task.allow_package_install,
        allow_deployment=global_limits.allow_deployment and task.allow_deployment,
        allow_paid_models=global_limits.allow_paid_models and task.allow_paid_models,
        require_destructive_approval=task.require_destructive_approval,
    )
