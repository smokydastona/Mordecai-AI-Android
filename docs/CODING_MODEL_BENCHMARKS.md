# Coding Model Benchmarks

**Status:** implemented and verified offline (Python test suite). Live provider access is optional and user-authorized only.

## Overview

A model that responds quickly is not necessarily a good coding model. Mordecai implements a reproducible coding benchmark system in `mordecai_core/coding_benchmarks.py` that evaluates models on code-related tasks using deterministic prompts and pattern-based scoring. Results are recorded with full provenance and are never presented as a universal measure of intelligence.

## Benchmark tasks

| Task | Description |
|---|---|
| `code_generation` | Write a function from a specification |
| `bug_identification` | Find the bug in a short snippet |
| `bug_correction` | Correct a buggy snippet |
| `refactoring` | Improve clarity without changing behavior |
| `test_generation` | Write unit tests for a function |
| `multi_file_reasoning` | Reason about code split across files |
| `architecture_analysis` | Analyze repository architecture |
| `long_context_retention` | Use information from earlier in a long context |
| `tool_calling` | Execute tool calls correctly |
| `structured_output` | Produce valid JSON matching a schema |
| `patch_correctness` | Verify a patch applies and is correct |

## Scoring

* Deterministic benchmark fixtures are used.
* Scoring is deterministic based on expected/avoid pattern presence or absence — not on LLM judging.
* Generated code is evaluated against executable tests wherever possible.
* Separates model quality, provider reliability, response latency, token consumption, tool compatibility, and context capacity.
* Models do not grade themselves as the sole source of benchmark truth; independent test assertions are used.

## Result provenance

Benchmark results are stored with:
* Model version
* Benchmark version
* Timestamp
* Environment
* Provider ID and endpoint type
* Per-task scores and pass/fail
* Overall score

Results are connected to routing: benchmark scores inform task-aware model selection via `IntelligentRouter.update_benchmark_scores()`.

## Quota safety

Users can benchmark only selected models to avoid unnecessarily consuming free provider quotas. Benchmarks use minimal token budgets where possible.

## Tests

`tests/test_coding_benchmarks.py` covers task enumeration, suite execution, selected-task runs, result serialization, and task categories using deterministic mock adapters — no network or external provider.
