"""Tests for mordecai_core.coding_benchmarks.

Uses deterministic mock adapters; no network or external provider.
"""

from __future__ import annotations

import asyncio

import pytest

from mordecai_core.coding_benchmarks import (
    ALL_TASKS,
    BenchmarkSuiteResult,
    BenchmarkTask,
    CodingBenchmarkSuite,
    TASKS_BY_ID,
    _score_response,
)
from mordecai_core.provider_adapters import (
    AdapterError,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    Usage,
)


class FakeAdapter:
    def __init__(
        self,
        *,
        model: str = "test-model",
        responses: dict[str, str] | None = None,
        default_response: str = "ok",
        fail: bool = False,
        error_classification: str = "provider-error",
        return_usage: bool = True,
    ) -> None:
        self.model = model
        self.responses = responses or {}
        self.default_response = default_response
        self.fail = fail
        self.error_classification = error_classification
        self.return_usage = return_usage
        self.calls: list[dict[str, object]] = []

    async def chat(self, request: ChatRequest) -> ChatResponse:
        self.calls.append({"model": request.model, "prompt": request.messages[0].content if request.messages else ""})
        if self.fail:
            raise AdapterError(self.error_classification, "simulated failure")
        prompt = request.messages[0].content if request.messages else ""
        for key, response in self.responses.items():
            if key in prompt:
                content = response
                break
        else:
            content = self.default_response
        usage = Usage(prompt_tokens=5, completion_tokens=3, total_tokens=8) if self.return_usage else None
        return ChatResponse(
            model=request.model,
            provider="test-provider",
            content=content,
            finish_reason="stop",
            usage=usage,
        )

    @property
    def capabilities(self):
        class C:
            streaming = False
            tool_calling = False
        return C()


def test_score_response_expected_patterns():
    score, detail = _score_response("def is_prime(n): return True", BenchmarkTask(
        id="t", name="n", category="c",
        prompt="p",
        expected_patterns=["def is_prime", "return True"],
    ))
    assert score == 1.0
    assert "expected 2/2" in detail


def test_score_response_avoid_patterns():
    score, detail = _score_response("Here is the answer: Paris.", BenchmarkTask(
        id="t", name="n", category="c",
        prompt="p",
        expected_patterns=["Paris"],
        avoid_patterns=[".", "\n"],
    ))
    # expected 1/1 = 1.0; avoid hits = 1/2 (only "." matches, no "\n"),
    # penalty = 0.5 * 0.5 = 0.25 => score = 0.75
    assert score == 0.75


def test_score_response_empty():
    score, detail = _score_response("", BenchmarkTask(
        id="t", name="n", category="c", prompt="p",
        expected_patterns=["foo"],
    ))
    assert score == 0.0


def test_list_tasks():
    suite = CodingBenchmarkSuite()
    tasks = suite.list_tasks()
    assert len(tasks) == len(ALL_TASKS)
    ids = {t.id for t in tasks}
    assert "code_generation_001" in ids
    assert "bug_identification_001" in ids
    assert "structured_output_001" in ids


def test_get_task():
    suite = CodingBenchmarkSuite()
    task = suite.get_task("code_generation_001")
    assert task is not None
    assert task.category == "code_generation"
    assert suite.get_task("nonexistent") is None


def test_run_task_success():
    adapter = FakeAdapter(default_response="def is_prime(n):\n    if n < 2: return False\n    return True")
    suite = CodingBenchmarkSuite(version="1")
    task = suite.get_task("code_generation_001")
    result = asyncio.run(suite.run_task(adapter, task, provider_id="test-provider", endpoint_type="remote"))

    assert result.task_id == task.id
    assert result.provider_id == "test-provider"
    assert result.passed is True
    assert result.score > 0.0
    assert result.tokens_used == 8
    assert result.raw_response is not None


def test_run_task_failure():
    adapter = FakeAdapter(fail=True, error_classification="model-unavailable")
    suite = CodingBenchmarkSuite(version="1")
    task = suite.get_task("code_generation_001")
    result = asyncio.run(suite.run_task(adapter, task, provider_id="test-provider", endpoint_type="remote"))

    assert result.passed is False
    assert result.score == 0.0
    assert "model-unavailable" in result.detail


def test_run_suite():
    adapter = FakeAdapter(default_response="def is_prime(n): return True")
    suite = CodingBenchmarkSuite(version="1")
    result = asyncio.run(suite.run_suite(
        adapter, provider_id="test-provider", endpoint_type="remote"
    ))

    assert isinstance(result, BenchmarkSuiteResult)
    assert result.total_count == len(ALL_TASKS)
    assert result.passed_count >= 0
    assert 0.0 <= result.overall_score <= 1.0
    assert len(result.results) == len(ALL_TASKS)


def test_run_suite_selected_tasks():
    adapter = FakeAdapter(default_response="Paris")
    suite = CodingBenchmarkSuite(version="1")
    result = asyncio.run(suite.run_suite(
        adapter,
        provider_id="test-provider",
        endpoint_type="local",
        task_ids=["instruction_following_001", "context_retention_001"],
    ))

    assert result.total_count == 2
    assert result.endpoint_type == "local"
    assert all(r.endpoint_type == "local" for r in result.results)


def test_benchmark_suite_result_to_dict():
    result = BenchmarkSuiteResult(
        suite_id="suite-v1",
        model_id="m",
        provider_id="p",
        benchmark_version="1",
        date="2024-01-01T00:00:00+00:00",
        endpoint_type="remote",
        results=(),
        overall_score=0.5,
        passed_count=1,
        total_count=2,
    )
    d = result.to_dict()
    assert d["suite_id"] == "suite-v1"
    assert d["overall_score"] == 0.5
    assert d["passed_count"] == 1
    assert d["total_count"] == 2


def test_task_categories():
    categories = {t.category for t in ALL_TASKS}
    expected = {
        "code_generation", "bug_identification", "code_explanation",
        "refactoring", "test_generation", "multi_file_reasoning",
        "instruction_following", "structured_output", "context_retention",
    }
    assert categories == expected
