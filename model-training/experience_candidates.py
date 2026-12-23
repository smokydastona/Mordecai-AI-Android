"""Verified engineering experience candidate pipeline (Phase 8).

Turns verified engineering task records into reviewable training candidates.
The pipeline is deliberately conservative: logs alone are insufficient;
verification evidence, secret scrubbing, schema/version provenance, and a
human review disposition are required before export.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{36,}"),
    re.compile(r"(?i)(api[_-]?key|token|password|secret)\s*[:=]\s*[^\s,]+"),
    re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----"),
)


@dataclass(frozen=True, slots=True)
class VerificationEvidence:
    tests_passed: bool
    build_passed: bool | None = None
    checks: tuple[str, ...] = ()
    verifier: str | None = None
    verified_at: str | None = None

    @property
    def sufficient(self) -> bool:
        return self.tests_passed and (self.build_passed is not False) and bool(self.checks) and bool(self.verifier)


@dataclass(frozen=True, slots=True)
class ExperienceCandidate:
    candidate_id: str
    task_family: str
    prompt: str
    response: str
    tool_trace: tuple[dict[str, Any], ...]
    verification: VerificationEvidence
    repository: str
    revision: str
    tool_schema_version: str
    secrets_scrubbed: bool
    review_status: str = "pending"
    rejection_reason: str | None = None

    def to_training_example(self) -> dict[str, Any]:
        if self.review_status != "approved":
            raise ValueError("Only approved experience candidates can be exported")
        if not self.verification.sufficient:
            raise ValueError("Candidate lacks sufficient independent verification evidence")
        if not self.secrets_scrubbed:
            raise ValueError("Candidate must be secret-scrubbed before export")
        return {
            "example_id": self.candidate_id,
            "task_family": self.task_family,
            "difficulty": "hard",
            "conversation": [
                {"role": "user", "content": self.prompt},
                {"role": "assistant", "content": self.response, "tool_calls": list(self.tool_trace)},
            ],
            "reviewed_by": self.verification.verifier,
            "review_status": "approved",
            "provenance": {
                "repository": self.repository,
                "revision": self.revision,
                "task_path": self.task_family,
            },
            "secrets_scrubbed": True,
            "failure_recovery": any(t.get("status") == "recovered" for t in self.tool_trace),
            "tool_schema_version": self.tool_schema_version,
        }


def scrub_text(text: str) -> tuple[str, bool]:
    found = False
    for pattern in SECRET_PATTERNS:
        scrubbed, count = pattern.subn("[REDACTED]", text)
        found = found or count > 0
        text = scrubbed
    return text, found


def scrub_candidate(candidate: ExperienceCandidate) -> ExperienceCandidate:
    prompt, prompt_found = scrub_text(candidate.prompt)
    response, response_found = scrub_text(candidate.response)
    traces: list[dict[str, Any]] = []
    trace_found = False
    for trace in candidate.tool_trace:
        cleaned = dict(trace)
        for key, value in list(cleaned.items()):
            if isinstance(value, str):
                cleaned[key], found = scrub_text(value)
                trace_found = trace_found or found
        traces.append(cleaned)
    return ExperienceCandidate(
        candidate_id=candidate.candidate_id,
        task_family=candidate.task_family,
        prompt=prompt,
        response=response,
        tool_trace=tuple(traces),
        verification=candidate.verification,
        repository=candidate.repository,
        revision=candidate.revision,
        tool_schema_version=candidate.tool_schema_version,
        secrets_scrubbed=candidate.secrets_scrubbed or prompt_found or response_found or trace_found,
        review_status=candidate.review_status,
        rejection_reason=candidate.rejection_reason,
    )


def deduplicate(candidates: list[ExperienceCandidate]) -> list[ExperienceCandidate]:
    seen: set[str] = set()
    result: list[ExperienceCandidate] = []
    for candidate in candidates:
        payload = json.dumps(
            {"prompt": candidate.prompt, "response": candidate.response, "trace": candidate.tool_trace},
            sort_keys=True,
            separators=(",", ":"),
        )
        digest = hashlib.sha256(payload.encode()).hexdigest()
        if digest not in seen:
            seen.add(digest)
            result.append(candidate)
    return result


def write_review_queue(candidates: list[ExperienceCandidate], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for candidate in candidates:
            f.write(json.dumps(asdict(candidate), sort_keys=True, default=str) + "\n")
