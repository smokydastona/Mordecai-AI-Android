from __future__ import annotations

import hashlib
import json
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import Enum
from pathlib import Path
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

    def __init__(
        self,
        timeout_seconds: float = 60.0,
        keep_seconds: float | None = None,
        state_dir: Path | None = None,
    ):
        self.timeout_seconds = timeout_seconds
        self.keep_seconds = keep_seconds or timeout_seconds
        self._lock = threading.RLock()
        self._open: dict[str, ApprovalRequest] = {}
        self._state_path = (state_dir / "action_approvals.json") if state_dir else None
        if self._state_path:
            self._state_path.parent.mkdir(parents=True, exist_ok=True)
            if not self._state_path.exists():
                self._persist()
            else:
                self._restore()

    def _persist(self) -> None:
        if not self._state_path:
            return
        payload = []
        for approval in self._open.values():
            payload.append({
                "id": approval.id,
                "task_id": approval.task_id,
                "binding": {
                    "session": approval.binding.session,
                    "device": approval.binding.device,
                    "lease": approval.binding.lease,
                    "tool": approval.binding.tool,
                    "arguments": approval.binding.arguments,
                },
                "title": approval.title,
                "detail": approval.detail,
                "created_at": approval.created_at.isoformat(),
                "expires_at": approval.expires_at.isoformat(),
                "state": approval.state,
                "decision": approval.decision,
            })
        temp = self._state_path.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temp.replace(self._state_path)

    def _restore(self) -> None:
        if not self._state_path or not self._state_path.exists():
            return
        try:
            payload = json.loads(self._state_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = []
        now = datetime.now(UTC)
        for item in payload if isinstance(payload, list) else []:
            if not isinstance(item, dict):
                continue
            binding_raw = item.get("binding")
            if not isinstance(binding_raw, dict):
                continue
            arguments = binding_raw.get("arguments")
            if not isinstance(arguments, dict):
                arguments = {}
            try:
                created_at = datetime.fromisoformat(str(item["created_at"]))
                expires_at = datetime.fromisoformat(str(item["expires_at"]))
            except (KeyError, ValueError, TypeError):
                continue
            approval = ApprovalRequest(
                id=str(item["id"]),
                task_id=str(item.get("task_id") or ""),
                binding=ActionBinding(
                    session=str(binding_raw.get("session") or ""),
                    device=str(binding_raw.get("device") or ""),
                    lease=str(binding_raw.get("lease") or ""),
                    tool=str(binding_raw.get("tool") or ""),
                    arguments=arguments,
                ),
                title=str(item.get("title") or ""),
                detail=str(item.get("detail") or ""),
                created_at=created_at,
                expires_at=expires_at,
                state="expired" if expires_at <= now else str(item.get("state") or "open"),
                decision=item.get("decision") if isinstance(item.get("decision"), str) else None,
            )
            self._open[approval.id] = approval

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
            self._persist()
        return approval

    def snapshot(self, approval_id: str) -> dict[str, Any] | None:
        with self._lock:
            approval = self._open.get(approval_id)
            if approval is None:
                return None
            if datetime.now(UTC) >= approval.expires_at:
                approval.state = "expired"
                self._persist()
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
            self._persist()
            return True

    def consume(self, approval_id: str, binding: ActionBinding) -> str | None:
        with self._lock:
            approval = self._open.get(approval_id)
            if approval is None:
                return None
            if datetime.now(UTC) >= approval.expires_at:
                approval.state = "expired"
                self._persist()
                return None
            if approval.state != "decided" or approval.decision is None:
                return None
            if approval.binding != binding:
                return None
            if approval.binding.arguments_digest() != binding.arguments_digest():
                return None
            decision = approval.decision
            approval.state = "used"
            self._persist()
            return decision
