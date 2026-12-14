from __future__ import annotations

import hashlib
import json
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any


@dataclass(frozen=True)
class ActionBinding:
    session: str
    device: str
    lease: str
    tool: str
    arguments: dict[str, Any]

    def arguments_digest(self) -> str:
        canonical = json.dumps(self.arguments, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class ApprovalRequest:
    id: str
    task_id: str
    binding: ActionBinding
    title: str
    detail: str
    created_at: datetime
    expires_at: datetime
    state: str = "open"
    decision: str | None = None


class PolicyDecision(str, Enum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


class StrictestPolicy:
    """Strictest-wins named rule evaluation."""

    def __init__(self) -> None:
        self._rules: dict[str, PolicyDecision] = {}

    def add(self, decision: str, rule: str) -> None:
        normalized = decision.strip().lower()
        if normalized not in {"allow", "ask", "deny"}:
            raise ValueError("invalid policy decision")
        self._rules[rule] = PolicyDecision(normalized)

    def evaluate(self, rules: list[str]) -> PolicyDecision:
        verdicts = [self._rules.get(rule, PolicyDecision.ALLOW) for rule in rules]
        if PolicyDecision.DENY in verdicts:
            return PolicyDecision.DENY
        if PolicyDecision.ASK in verdicts:
            return PolicyDecision.ASK
        return PolicyDecision.ALLOW


class ActionApprovalCenter:
    """Single-use, argument-bound, expiring approval center."""

    def __init__(self, timeout_seconds: float = 60.0, keep_seconds: float | None = None):
        self.timeout_seconds = timeout_seconds
        self.keep_seconds = keep_seconds or timeout_seconds
        self._lock = threading.RLock()
        self._open: dict[str, ApprovalRequest] = {}

    def open(self, task_id: str, binding: ActionBinding, title: str, detail: str) -> ApprovalRequest:
        now = datetime.now(UTC)
        approval = ApprovalRequest(
            id=f"ap_{uuid.uuid4().hex[:12]}",
            task_id=task_id,
            binding=binding,
            title=title,
            detail=detail,
            created_at=now,
            expires_at=now + timedelta(seconds=self.timeout_seconds),
        )
        with self._lock:
            self._open[approval.id] = approval
        return approval

    def snapshot(self, approval_id: str) -> dict[str, Any] | None:
        with self._lock:
            approval = self._open.get(approval_id)
            if approval is None:
                return None
            if datetime.now(UTC) >= approval.expires_at:
                approval.state = "expired"
            return {
                "id": approval.id,
                "task_id": approval.task_id,
                "title": approval.title,
                "detail": approval.detail,
                "state": approval.state,
                "decision": approval.decision,
                "expires_at": approval.expires_at.isoformat(),
                "binding": {
                    "session": approval.binding.session,
                    "device": approval.binding.device,
                    "lease": approval.binding.lease,
                    "tool": approval.binding.tool,
                    "arguments_digest": approval.binding.arguments_digest(),
                },
            }

    def decide(self, approval_id: str, decision: str) -> bool:
        normalized = decision.strip().lower()
        if normalized not in {"allow_once", "allow_task", "allow_always", "deny", "take_over"}:
            return False
        with self._lock:
            approval = self._open.get(approval_id)
            if approval is None:
                return False
            if datetime.now(UTC) >= approval.expires_at:
                approval.state = "expired"
                return False
            if approval.state not in {"open", "decided"}:
                return False
            approval.state = "decided"
            approval.decision = normalized
            return True

    def consume(self, approval_id: str, binding: ActionBinding) -> str | None:
        with self._lock:
            approval = self._open.get(approval_id)
            if approval is None:
                return None
            if datetime.now(UTC) >= approval.expires_at:
                approval.state = "expired"
                return None
            if approval.state != "decided" or approval.decision is None:
                return None
            if approval.binding != binding:
                return None
            if approval.binding.arguments_digest() != binding.arguments_digest():
                return None
            decision = approval.decision
            approval.state = "used"
            return decision
