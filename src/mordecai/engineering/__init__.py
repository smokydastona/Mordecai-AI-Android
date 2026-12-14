"""
Engineering subsystem – core services for the coding‑agent.
"""

from .agent_service import EngineeringService
from .task_manager import init_task_manager
from .specialist_agents import SPECIALISTS, Orchestrator
from .tool_registry import default_tool_registry, ToolRegistry
from .context_engine import ContextEngine

__all__ = [
    "EngineeringService",
    "TaskManager",
    "SPECIALISTS",
    "Orchestrator",
    "ToolRegistry",
    "ContextEngine",
]
