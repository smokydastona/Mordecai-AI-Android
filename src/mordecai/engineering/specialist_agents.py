"""
Specialist Engineering Agents – cooperating roles with defined responsibilities.

Each agent shares a task/evidence store but may NOT approve its own work.
The independent verifier must cite executed evidence (test, static, build results),
not agreement between agents.

Six core roles are defined per the workflow specification:
  1. architect
  2. repository_analyst
  3. developer
  4. debugger
  5. test_engineer
  6. security_reviewer
  7. performance_engineer
  8. android_engineer
  9. linux_engineer
 10. documentation_engineer
 11. verifier
 12. operator

The orchestrator selects a role based on the current task phase and
delivers the appropriate plan, tool calls, and evidence.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
from mordecai.engineering.tool_registry import WRITE_TOOL_IDS

from mordecai.engineering.workflow import Evidence, CodingTask, ROLES, REPAIR_CYCLE, EVIDENCE_KINDS


# --------------------------------------------------------------------------- #
# Agent definitions – each role has a responsibility scope and
# a set of preferred tools / evidence kinds.
# --------------------------------------------------------------------------- #

@dataclass
class SpecialistAgent:
    """Minimal description of a specialist role."""
    role: str
    title: str
    responsibilities: List[str] = field(default_factory=list)
    preferred_evidence_kinds: List[str] = field(default_factory=list)
    forbidden_actions: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class SpecialistIdentity:
    identity_id: str
    role: str
    provider: str
    model: str
    tool_permissions: tuple[str, ...]


def build_specialist_identity(role: str, provider: str = "rule-based",
                              model: str = "deterministic", tool_permissions: tuple[str, ...] = ()) -> SpecialistIdentity:
    if role not in SPECIALISTS:
        raise ValueError(f"unknown specialist role: {role}")
    if role == "verifier":
        unauthorized_writes = sorted(WRITE_TOOL_IDS.intersection(tool_permissions))
        if unauthorized_writes:
            raise ValueError(
                f"independent verifier cannot receive write tools: {unauthorized_writes}"
            )
    return SpecialistIdentity(
        identity_id=f"specialist:{role}:{provider}:{model}".replace(" ", "-"),
        role=role,
        provider=provider,
        model=model,
        tool_permissions=tuple(tool_permissions),
    )

# Pre‑instantiated agents – one per role
SPECIALISTS = {
    "architect": SpecialistAgent(
        role="architect",
        title="Principal Architect",
        responsibilities=[
            "Design overall system architecture",
            "Define component boundaries and interfaces",
            "Select technologies and frameworks",
            "Produce high‑level diagrams",
        ],
        preferred_evidence_kinds={"benchmark", "manual_observation"},
        forbidden_actions={"modify_source", "run_tests"},
    ),
    "repository_analyst": SpecialistAgent(
        role="repository_analyst",
        title="Repository Analyst",
        responsibilities=[
            "Map codebase structure",
            "Extract import / call graphs",
            "Identify relevant symbols and dependencies",
            "Highlight recent modifications",
        ],
        preferred_evidence_kinds={"reproduction", "benchmark"},
        forbidden_actions={"modify_source"},
    ),
    "developer": SpecialistAgent(
        role="developer",
        title="Senior Software Developer",
        responsibilities=[
            "Write and modify source code",
            "Apply minimal, reviewable diffs",
            "Create or update tests",
        ],
        preferred_evidence_kinds={"test_execution", "diff"},
        forbidden_actions={"approve_own_changes"},
    ),
    "debugger": SpecialistAgent(
        role="debugger",
        title="Debugging Specialist",
        responsibilities=[
            "Reproduce failures",
            "Identify root cause",
            "Form and test hypotheses",
        ],
        preferred_evidence_kinds={"reproduction", "manual_observation"},
        forbidden_actions={"approve_own_changes", "modify_source"},
    ),
    "test_engineer": SpecialistAgent(
        role="test_engineer",
        title="Test Engineer",
        responsibilities=[
            "Write regression tests",
            "Run targeted and full test suites",
            "Validate fixes against test battery",
        ],
        preferred_evidence_kinds={"test_execution", "benchmark"},
        forbidden_actions={"modify_source"},
    ),
    "security_reviewer": SpecialistAgent(
        role="security_reviewer",
        title="Security Engineer",
        responsibilities=[
            "Static security analysis",
            "Identify OWASP‑type issues",
            "Review for secret leakage",
        ],
        preferred_evidence_kinds={"static_analysis", "benchmark"},
        forbidden_actions={"modify_source"},
    ),
    "performance_engineer": SpecialistAgent(
        role="performance_engineer",
        title="Performance Engineer",
        responsibilities=[
            "Benchmark runtime characteristics",
            "Measure memory/CPU usage",
            "Optimise hot paths",
        ],
        preferred_evidence_kinds={"benchmark"},
        forbidden_actions={"modify_source"},
    ),
    "android_engineer": SpecialistAgent(
        role="android_engineer",
        title="Android Engineer",
        responsibilities=[
            "Inspect Android‑specific code",
            "Run uiautomator / monkey tests",
            "Validate manifest and permissions",
        ],
        preferred_evidence_kinds={"reproduction", "benchmark"},
        forbidden_actions={"modify_source"},
    ),
    "linux_engineer": SpecialistAgent(
        role="linux_engineer",
        title="Linux Engineer",
        responsibilities=[
            "Inspect Linux‑specific code",
            "Run build and test on Linux hosts",
            "Validate build systems (cmake, meson)",
        ],
        preferred_evidence_kinds={"reproduction", "benchmark"},
        forbidden_actions={"modify_source"},
    ),
    "documentation_engineer": SpecialistAgent(
        role="documentation_engineer",
        title="Documentation Engineer",
        responsibilities=[
            "Update README / CHANGELOG",
            "Synchronize docs with code changes",
            "Generate documentation artefacts",
        ],
        preferred_evidence_kinds={"manual_observation"},
        forbidden_actions={"modify_source"},
    ),
    "verifier": SpecialistAgent(
        role="verifier",
        title="Independent Verifier",
        responsibilities=[
            "Check that implementation matches specification",
            "Run independent test suite",
            "Review diff for unintended changes",
            "Approve or reject changes",
        ],
        preferred_evidence_kinds={"test_execution", "diff", "benchmark", "static_analysis"},
        forbidden_actions={"modify_source", "approve_own_implementation"},
    ),
    "operator": SpecialistAgent(
        role="operator",
        title="Operator",
        responsibilities=[
            "Approve destructive operations",
            "Manage permission escalations",
            "Final merge / deploy decision",
        ],
        preferred_evidence_kinds=None,  # type: ignore
        forbidden_actions={"modify_source"},
    ),
}

# --------------------------------------------------------------------------- #
# Orchestrator – selects and coordinates agents
# --------------------------------------------------------------------------- #

class Orchestrator:
    """Select a specialist role for the current phase and coordinate work."""

    def __init__(self, task: CodingTask) -> None:
        self.task = task

    def select_role(self, phase: str) -> SpecialistAgent:
        """Return the appropriate specialist for the given workflow phase."""
        role_map = {
            "reproduce": "debugger",
            "root_cause": "debugger",
            "regression_test": "test_engineer",
            "fix": "developer",
            "targeted_tests": "test_engineer",
            "regression_tests": "test_engineer",
            "static_security": "security_reviewer",
            "diff_review": "verifier",
        }
        role_name = role_map.get(phase)
        if not role_name:
            raise ValueError(f"unknown phase {phase!r}")
        if role_name not in SPECIALISTS:
            raise KeyError(f"specialist {role_name} not defined")
        return SPECIALISTS[role_name]

    def coordinate_evidence(
        self,
        role: SpecialistAgent,
        step_evidence: List[Evidence],
    ) -> List[Evidence]:
        """Add role‑specific provenance and ensure independent verification."""
        # Tag each evidence entry with the role
        enriched = []
        for ev in step_evidence:
            enriched.append(
                Evidence(
                    kind=ev.kind,
                    summary=ev.summary,
                    detail=f"collected by {role.role}: {ev.detail}",
                    at=ev.at,
                )
            )
        return enriched

    def verify_own_implementation_disallowed(self, role_name: str) -> None:
        """Raise if a role tries to approve its own implementation."""
        forbidden = SPECIALISTS.get(role_name, SpecialistAgent("", "",)).forbidden_actions
        if "approve_own_implementation" in forbidden or "approve_own_changes" in forbidden:
            raise RuntimeError(
                f"Role {role_name} must not approve its own implementation"
            )


# --------------------------------------------------------------------------- #
# Example usage – how the orchestrator is invoked in the runtime
# --------------------------------------------------------------------------- #

def run_phase(
    task: CodingTask,
    phase: str,
    *,
    evidence: List[Evidence] | None = None,
) -> List[Evidence]:
    """Run a single phase of the repair cycle, returning enriched evidence."""
    orch = Orchestrator(task)
    role = orch.select_role(phase)
    orch.verify_own_implementation_disallowed(role.role)

    # If the caller supplied evidence, enrich it; otherwise return empty list.
    if evidence is not None:
        return orch.coordinate_evidence(role, evidence)
    return []
