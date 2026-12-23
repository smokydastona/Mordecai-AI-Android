from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_MODULE_PATH = Path(__file__).parents[1] / "model-training" / "experience_candidates.py"
_SPEC = importlib.util.spec_from_file_location("experience_candidates", _MODULE_PATH)
assert _SPEC and _SPEC.loader
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules["experience_candidates"] = _MODULE
_SPEC.loader.exec_module(_MODULE)
ExperienceCandidate = _MODULE.ExperienceCandidate
VerificationEvidence = _MODULE.VerificationEvidence
scrub_candidate = _MODULE.scrub_candidate
deduplicate = _MODULE.deduplicate


def candidate(**overrides):
    values = {
        "candidate_id": "exp-1",
        "task_family": "coding",
        "prompt": "Fix the parser",
        "response": "I fixed and tested the parser",
        "tool_trace": ({"tool": "run_tests", "status": "completed"},),
        "verification": VerificationEvidence(True, True, ("pytest",), "verifier", "2026-12-23T00:00:00Z"),
        "repository": "Mordecai-AI-Android",
        "revision": "2c6cee8",
        "tool_schema_version": "0.1.0",
        "secrets_scrubbed": True,
        "review_status": "approved",
    }
    values.update(overrides)
    return ExperienceCandidate(**values)


def test_verified_candidate_exports_and_unverified_candidate_does_not():
    assert candidate().to_training_example()["review_status"] == "approved"
    with pytest.raises(ValueError):
        candidate(verification=VerificationEvidence(False, True, (), None)).to_training_example()


def test_scrub_and_deduplicate():
    scrubbed = scrub_candidate(candidate(response="token=sk-abcdefghijklmnopqrstuvwxyz123456"))
    assert "sk-" not in scrubbed.response
    assert scrubbed.secrets_scrubbed is True
    assert len(deduplicate([candidate(), candidate(candidate_id="exp-2")])) == 1
