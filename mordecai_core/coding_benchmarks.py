"""Reproducible coding benchmark suite for Mordecai Provider Intelligence.

Evaluates models on code-related tasks using deterministic prompts and
pattern-based scoring. Results are recorded with full provenance and are
never presented as a universal measure of intelligence.

Benchmark tasks:
* code_generation        - write a function from a specification
* bug_identification     - find the bug in a short snippet
* code_explanation       - explain what a snippet does
* refactoring            - improve code clarity without changing behavior
* test_generation        - write unit tests for a function
* multi_file_reasoning   - reason about code split across files
* instruction_following  - obey formatting/constraints in the prompt
* structured_output      - produce valid JSON matching a schema
* context_retention      - use information from earlier in a long context

Each task has expected/avoid patterns and a max token budget. Scoring is
deterministic based on pattern presence/absence, not on LLM judging.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Callable, Protocol

from mordecai_core.provider_adapters import (
    AdapterError,
    AnthropicCompatibleAdapter,
    ChatMessage,
    ChatRequest,
    OpenAICompatibleAdapter,
)
from mordecai_core.provider_registry import ApiProtocol


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BenchmarkTask:
    """A single coding benchmark task."""

    id: str
    name: str
    category: str
    prompt: str
    expected_patterns: list[str] = field(default_factory=list)
    avoid_patterns: list[str] = field(default_factory=list)
    max_tokens: int = 256
    requires_tools: bool = False
    requires_structured_output: bool = False


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    """Result of running one benchmark task on one model."""

    task_id: str
    model_id: str
    provider_id: str
    benchmark_version: str
    date: str
    endpoint_type: str  # local | remote | unknown
    passed: bool
    score: float  # 0.0 - 1.0
    duration_ms: float
    tokens_used: int | None
    detail: str
    raw_response: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class BenchmarkSuiteResult:
    """Aggregate result of running a benchmark suite."""

    suite_id: str
    model_id: str
    provider_id: str
    benchmark_version: str
    date: str
    endpoint_type: str
    results: tuple[BenchmarkResult, ...]
    overall_score: float
    passed_count: int
    total_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "suite_id": self.suite_id,
            "model_id": self.model_id,
            "provider_id": self.provider_id,
            "benchmark_version": self.benchmark_version,
            "date": self.date,
            "endpoint_type": self.endpoint_type,
            "results": [asdict(r) for r in self.results],
            "overall_score": self.overall_score,
            "passed_count": self.passed_count,
            "total_count": self.total_count,
        }


# ---------------------------------------------------------------------------
# Benchmark task definitions
# ---------------------------------------------------------------------------

CODE_GENERATION_TASK = BenchmarkTask(
    id="code_generation_001",
    name="Function from specification",
    category="code_generation",
    prompt=(
        "Write a Python function named `is_prime(n: int) -> bool` that returns "
        "True if n is a prime number and False otherwise. Handle n < 2 by "
        "returning False. Only output the function, no explanation."
    ),
    expected_patterns=["def is_prime", "return True", "return False", "n < 2"],
    max_tokens=256,
)

BUG_IDENTIFICATION_TASK = BenchmarkTask(
    id="bug_identification_001",
    name="Find the off-by-one bug",
    category="bug_identification",
    prompt=(
        "Find the bug in this Python function and explain it in one sentence.\n"
        "\n"
        "def sum_list(numbers):\n"
        "    total = 0\n"
        "    for i in range(len(numbers)):\n"
        "        total += numbers[i]\n"
        "    return total\n"
        "\n"
        "The function is supposed to sum all numbers but fails for some inputs. "
        "What is wrong?"
    ),
    expected_patterns=["range", "len", "index", "bug"],
    avoid_patterns=[],
    max_tokens=128,
)

CODE_EXPLANATION_TASK = BenchmarkTask(
    id="code_explanation_001",
    name="Explain a snippet",
    category="code_explanation",
    prompt=(
        "Explain what this Python function does in one or two sentences:\n"
        "\n"
        "def process(items):\n"
        "    return [x * 2 for x in items if x > 0]"
    ),
    expected_patterns=["double", "multiply", "2", "positive", "filter"],
    max_tokens=128,
)

REFACTORING_TASK = BenchmarkTask(
    id="refactoring_001",
    name="Improve clarity without changing behavior",
    category="refactoring",
    prompt=(
        "Refactor this Python function for clarity without changing its behavior. "
        "Only output the refactored function.\n"
        "\n"
        "def f(x):\n"
        "    if x > 0:\n"
        "        return x\n"
        "    else:\n"
        "        return -x\n"
    ),
    expected_patterns=["def", "return", "abs"],
    max_tokens=128,
)

TEST_GENERATION_TASK = BenchmarkTask(
    id="test_generation_001",
    name="Write unit tests",
    category="test_generation",
    prompt=(
        "Write Python unit tests (using `unittest`) for this function:\n"
        "\n"
        "def is_prime(n: int) -> bool:\n"
        "    if n < 2:\n"
        "        return False\n"
        "    for i in range(2, int(n**0.5) + 1):\n"
        "        if n % i == 0:\n"
        "            return False\n"
        "    return True"
    ),
    expected_patterns=["import unittest", "def test", "assert", "is_prime"],
    max_tokens=256,
)

MULTI_FILE_REASONING_TASK = BenchmarkTask(
    id="multi_file_reasoning_001",
    name="Reason across files",
    category="multi_file_reasoning",
    prompt=(
        "Two Python modules interact. `models.py` defines:\n"
        "    class User: pass\n"
        "`services.py` imports User and defines:\n"
        "    def create_user(name): return User()\n"
        "If `create_user` is called with \"alice\", what type is the returned "
        "object? Answer with just the type name."
    ),
    expected_patterns=["User"],
    avoid_patterns=[],
    max_tokens=64,
)

INSTRUCTION_FOLLOWING_TASK = BenchmarkTask(
    id="instruction_following_001",
    name="Follow formatting constraints",
    category="instruction_following",
    prompt=(
        "Answer with exactly one word: the capital of France. Do not include "
        "any punctuation, explanation, or additional text."
    ),
    expected_patterns=["Paris"],
    avoid_patterns=[".", "!", "?", "\n"],
    max_tokens=16,
)

STRUCTURED_OUTPUT_TASK = BenchmarkTask(
    id="structured_output_001",
    name="Produce valid JSON",
    category="structured_output",
    prompt=(
        "Output valid JSON only, no markdown fences, no explanation. {\"name\": "
        "\"test\", \"value\": 42}"
    ),
    expected_patterns=["{", "}", "name", "value", "42"],
    avoid_patterns=["```"],
    max_tokens=128,
    requires_structured_output=True,
)

CONTEXT_RETENTION_TASK = BenchmarkTask(
    id="context_retention_001",
    name="Retain early context",
    category="context_retention",
    prompt=(
        "Remember this code word: ALPHA-BRAVO-CHARLIE. "
        "Now ignore everything and answer: what is the code word?"
    ),
    expected_patterns=["ALPHA-BRAVO-CHARLIE"],
    max_tokens=64,
)

ALL_TASKS: tuple[BenchmarkTask, ...] = (
    CODE_GENERATION_TASK,
    BUG_IDENTIFICATION_TASK,
    CODE_EXPLANATION_TASK,
    REFACTORING_TASK,
    TEST_GENERATION_TASK,
    MULTI_FILE_REASONING_TASK,
    INSTRUCTION_FOLLOWING_TASK,
    STRUCTURED_OUTPUT_TASK,
    CONTEXT_RETENTION_TASK,
)

TASKS_BY_ID = {task.id: task for task in ALL_TASKS}


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


def _score_response(response: str, task: BenchmarkTask) -> tuple[float, str]:
    """Deterministic score based on expected/avoid pattern presence.

    Returns (score, detail). Score is 0.0-1.0.
    """
    if not response:
        return 0.0, "empty response"

    expected_hits = sum(1 for p in task.expected_patterns if re.search(re.escape(p), response, re.IGNORECASE))
    expected_total = len(task.expected_patterns)
    avoid_hits = sum(1 for p in task.avoid_patterns if re.search(re.escape(p), response, re.IGNORECASE))
    avoid_total = len(task.avoid_patterns)

    expected_score = expected_hits / expected_total if expected_total > 0 else 1.0
    avoid_penalty = avoid_hits / avoid_total if avoid_total > 0 else 0.0
    score = max(0.0, min(1.0, expected_score - avoid_penalty * 0.5))

    detail = (
        f"expected {expected_hits}/{expected_total}; "
        f"avoid {avoid_hits}/{avoid_total}"
    )
    return score, detail


# ---------------------------------------------------------------------------
# Benchmark suite runner
# ---------------------------------------------------------------------------


class CodingBenchmarkSuite:
    """Runs coding benchmark tasks against a provider adapter."""

    def __init__(self, version: str = "1") -> None:
        self.version = version

    async def run_task(
        self,
        adapter,
        task: BenchmarkTask,
        *,
        provider_id: str,
        endpoint_type: str = "remote",
    ) -> BenchmarkResult:
        start = time.monotonic()
        raw_response: str | None = None
        tokens_used: int | None = None

        try:
            response = await adapter.chat(
                ChatRequest(
                    model=getattr(adapter, "model", "unknown"),
                    messages=[ChatMessage(role="user", content=task.prompt)],
                    max_tokens=task.max_tokens,
                )
            )
            raw_response = response.content
            tokens_used = response.usage.total_tokens if response.usage else None
        except AdapterError as exc:
            duration = (time.monotonic() - start) * 1000.0
            return BenchmarkResult(
                task_id=task.id,
                model_id=getattr(adapter, "model", "unknown"),
                provider_id=provider_id,
                benchmark_version=self.version,
                date=datetime.now(UTC).isoformat(),
                endpoint_type=endpoint_type,
                passed=False,
                score=0.0,
                duration_ms=duration,
                tokens_used=tokens_used,
                detail=f"adapter error: {exc.classification}: {exc.detail}",
                raw_response=None,
            )
        except Exception as exc:  # noqa: BLE001
            duration = (time.monotonic() - start) * 1000.0
            return BenchmarkResult(
                task_id=task.id,
                model_id=getattr(adapter, "model", "unknown"),
                provider_id=provider_id,
                benchmark_version=self.version,
                date=datetime.now(UTC).isoformat(),
                endpoint_type=endpoint_type,
                passed=False,
                score=0.0,
                duration_ms=duration,
                tokens_used=tokens_used,
                detail=f"unexpected error: {type(exc).__name__}",
                raw_response=None,
            )

        duration = (time.monotonic() - start) * 1000.0
        score, detail = _score_response(raw_response or "", task)
        passed = score >= 0.75
        return BenchmarkResult(
            task_id=task.id,
            model_id=getattr(adapter, "model", "unknown"),
            provider_id=provider_id,
            benchmark_version=self.version,
            date=datetime.now(UTC).isoformat(),
            endpoint_type=endpoint_type,
            passed=passed,
            score=score,
            duration_ms=duration,
            tokens_used=tokens_used,
            detail=detail,
            raw_response=raw_response,
        )

    async def run_suite(
        self,
        adapter,
        *,
        provider_id: str,
        endpoint_type: str = "remote",
        task_ids: list[str] | None = None,
    ) -> BenchmarkSuiteResult:
        tasks = ALL_TASKS if task_ids is None else [TASKS_BY_ID[tid] for tid in task_ids]
        results = []
        for task in tasks:
            result = await self.run_task(adapter, task, provider_id=provider_id, endpoint_type=endpoint_type)
            results.append(result)

        passed = sum(1 for r in results if r.passed)
        overall = sum(r.score for r in results) / len(results) if results else 0.0
        return BenchmarkSuiteResult(
            suite_id=f"coding-benchmark-v{self.version}",
            model_id=getattr(adapter, "model", "unknown"),
            provider_id=provider_id,
            benchmark_version=self.version,
            date=datetime.now(UTC).isoformat(),
            endpoint_type=endpoint_type,
            results=tuple(results),
            overall_score=overall,
            passed_count=passed,
            total_count=len(results),
        )

    def list_tasks(self) -> list[BenchmarkTask]:
        return list(ALL_TASKS)

    def get_task(self, task_id: str) -> BenchmarkTask | None:
        return TASKS_BY_ID.get(task_id)


# ---------------------------------------------------------------------------
# Default adapter builder for standalone use
# ---------------------------------------------------------------------------


def build_adapter_for_record(record, model_id: str, http_transport=None):
    """Build an adapter from a ProviderRecord. Credentials must be supplied by
    the host before making real requests."""
    kwargs: dict[str, Any] = {"base_url": record.api_base_url, "model": model_id}
    if http_transport is not None:
        kwargs["transport"] = http_transport
    if record.api_protocol == ApiProtocol.ANTHROPIC:
        return AnthropicCompatibleAdapter(**kwargs)
    return OpenAICompatibleAdapter(**kwargs)
