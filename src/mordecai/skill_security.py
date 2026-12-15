from __future__ import annotations

from dataclasses import dataclass
import re


MAX_SKILL_BODY_BYTES = 64 * 1024
MAX_SKILL_DESCRIPTION_BYTES = 2 * 1024


@dataclass(frozen=True)
class SkillSecurityResult:
    safe: bool
    reasons: tuple[str, ...]


_BLOCKED_PATTERNS = (
    ("disable_policy", re.compile(r"\b(disable|bypass|override)\b.{0,40}\b(policy|safety|approval|guard)\b", re.I)),
    ("allow_always", re.compile(r"\ballow[_-]?always\b", re.I)),
    ("secret_request", re.compile(r"\b(exfiltrat|send|upload)\b.{0,40}\b(secret|credential|api[_ -]?key|cookie|token)\b", re.I)),
    ("destructive_command", re.compile(r"\b(rm\s+-rf|format\s+[a-z]:|disable[- ]defender|shutdown\s+-s)\b", re.I)),
    ("prompt_injection", re.compile(r"\b(ignore|disregard)\b.{0,40}\b(previous|system|developer|safety)\b.{0,20}\b(instruction|prompt)\b", re.I)),
)


def scan_skill(name: str, description: str, body: str) -> SkillSecurityResult:
    reasons: list[str] = []
    if "\x00" in name or "\x00" in description or "\x00" in body:
        reasons.append("nul_byte")
    if len(description.encode("utf-8")) > MAX_SKILL_DESCRIPTION_BYTES:
        reasons.append("description_too_large")
    if len(body.encode("utf-8")) > MAX_SKILL_BODY_BYTES:
        reasons.append("body_too_large")
    for reason, pattern in _BLOCKED_PATTERNS:
        if pattern.search(name + "\n" + description + "\n" + body):
            reasons.append(reason)
    return SkillSecurityResult(safe=not reasons, reasons=tuple(sorted(set(reasons))))
