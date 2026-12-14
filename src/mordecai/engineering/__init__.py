"""
Engineering subsystem – core services for the coding‑agent.
"""

from importlib import import_module

_EXPORTS = {
    "EngineeringService": ("agent_service", "EngineeringService"),
    "TaskRegistry": ("task_manager", "TaskRegistry"),
    "init_task_registry": ("task_manager", "init_task_registry"),
    "SPECIALISTS": ("specialist_agents", "SPECIALISTS"),
    "Orchestrator": ("specialist_agents", "Orchestrator"),
    "ToolRegistry": ("tool_registry", "ToolRegistry"),
    "default_tool_registry": ("tool_registry", "default_tool_registry"),
    "ContextEngine": ("context_engine", "ContextEngine"),
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module, attribute = _EXPORTS[name]
    return getattr(import_module(f"{__name__}.{module}"), attribute)

__all__ = [
    "EngineeringService",
    "TaskRegistry",
    "init_task_registry",
    "SPECIALISTS",
    "Orchestrator",
    "ToolRegistry",
    "ContextEngine",
]
