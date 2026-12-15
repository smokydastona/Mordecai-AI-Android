"""Phase 7 -- verification levels and benchmark evaluation.

The distinction the mission insists on, encoded as data: syntax
validation, static analysis, test *discovery/collection*, actual test
*execution*, integration, build, device install, runtime verification
and benchmark results are different evidence levels and must never be
conflated (a clean collection run is not a passing suite).
"""
from __future__ import annotations

import math
import os
import re
import sys
import time
from pathlib import Path
from typing import Protocol
from dataclasses import dataclass, field
from enum import Enum, StrEnum


class Level(str, Enum):
    SYNTAX = "syntax_validation"
    STATIC = "static_analysis"
    DISCOVERY = "test_discovery"
    COLLECTION = "test_collection"
    EXECUTION = "test_execution"
    INTEGRATION = "integration_testing"
    BUILD = "build_verification"
    DEVICE_INSTALL = "device_installation"
    DEVICE_RUNTIME = "device_runtime_verification"
    BENCHMARK = "benchmark_result"
    INDEPENDENT_REVIEW = "independent_review"


class VerificationLevel(StrEnum):
    SYNTAX = "syntax"
    STATIC_ANALYSIS = "static_analysis"
    TEST_DISCOVERY = "test_discovery"
    TEST_EXECUTION = "test_execution"
    INTEGRATION = "integration"
    BUILD = "build"
    DEVICE_INSTALL = "device_install"
    DEVICE_RUNTIME = "device_runtime"
    INDEPENDENT_REVIEW = "independent_review"


# Ordering is evidentiary strength for a single claim, not a workflow order.
STRENGTH = {lvl: i for i, lvl in enumerate(Level)}


class VerificationError(RuntimeError):
    pass


@dataclass
class VerificationResult:
    task_id: str
    status: str
    passed: bool
    checks: list[dict] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    verifier_identity: str | None = None

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "status": self.status,
            "passed": self.passed,
            "checks": self.checks,
            "evidence": self.evidence,
            "blockers": self.blockers,
            "verifier_identity": self.verifier_identity,
        }


@dataclass
class VerificationRecord:
    level: Level
    name: str
    passed: bool
    detail: str = ""
    evidence: dict = field(default_factory=dict)
    at: float = field(default_factory=time.time)
    task_id: str = ""
    source_revision: str = ""
    command: list[str] = field(default_factory=list)
    exit_code: int | None = None
    started_at: float | None = None
    ended_at: float | None = None
    timeout_status: bool = False
    captured_output: str = ""
    redacted_errors: str = ""
    executor_identity: str = "verifier"
    environment: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        d["level"] = self.level.value
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "VerificationRecord":
        if not isinstance(data, dict):
            raise VerificationError("verification record must be an object")
        try:
            level = Level(data["level"])
        except (KeyError, ValueError, TypeError) as exc:
            raise VerificationError("verification record has an invalid level") from exc

        command = data.get("command")
        if not isinstance(command, list) or not all(isinstance(part, str) for part in command):
            command = []

        def optional_time(value: object) -> float | None:
            if type(value) not in (int, float) or not math.isfinite(value):
                return None
            return float(value)

        exit_code = data.get("exit_code")
        if type(exit_code) is not int:
            exit_code = None
        evidence = data.get("evidence")
        environment = data.get("environment")
        recorded_at = optional_time(data.get("at"))
        return cls(
            level=level,
            name=str(data.get("name") or ""),
            passed=data.get("passed") is True,
            detail=str(data.get("detail") or ""),
            evidence=evidence if isinstance(evidence, dict) else {},
            at=recorded_at if recorded_at is not None else time.time(),
            task_id=str(data.get("task_id") or ""),
            source_revision=str(data.get("source_revision") or ""),
            command=command,
            exit_code=exit_code,
            started_at=optional_time(data.get("started_at")),
            ended_at=optional_time(data.get("ended_at")),
            timeout_status=data.get("timeout_status") is not False,
            captured_output=str(data.get("captured_output") or ""),
            redacted_errors=str(data.get("redacted_errors") or ""),
            executor_identity=str(data.get("executor_identity") or ""),
            environment=environment if isinstance(environment, dict) else {},
        )


_EXECUTED_VERIFICATION_LEVELS = {
    Level.EXECUTION,
    Level.INTEGRATION,
    Level.BUILD,
    Level.DEVICE_INSTALL,
    Level.DEVICE_RUNTIME,
}


def has_successful_task_verification(
    task_id: str, records: list[VerificationRecord]
) -> bool:
    if not task_id or not records:
        return False

    for record in records:
        start = record.started_at
        end = record.ended_at
        if (
            record.task_id != task_id
            or record.passed is not True
            or type(record.exit_code) is not int
            or record.exit_code != 0
            or record.timeout_status is not False
            or not isinstance(record.command, list)
            or not record.command
            or not record.command[0]
            or any(not isinstance(part, str) for part in record.command)
            or type(start) not in (int, float)
            or type(end) not in (int, float)
            or not math.isfinite(start)
            or not math.isfinite(end)
            or end < start
            or not record.executor_identity.strip()
        ):
            return False

    return any(record.level in _EXECUTED_VERIFICATION_LEVELS for record in records)


_PYTEST_SUMMARY_RX = re.compile(
    r"(?:(?P<failed>\d+) failed)?,?\s*(?:(?P<passed>\d+) passed)?,?\s*"
    r"(?:(?P<errors>\d+) errors?)?,?\s*(?:(?P<skipped>\d+) skipped)?")


def classify_pytest_output(output: str, exit_code: int,
                           *, collected_only: bool = False) -> VerificationRecord:
    """Classify pytest stdout honestly.

    ``--collect-only`` (or output with 'collected' but no passed/failed
    summary) yields a COLLECTION record -- never EXECUTION. A real run
    yields EXECUTION with parsed counts.
    """
    text = output or ""
    m = re.search(r"=+\s*(?P<body>(?:\d+ (?:failed|passed|errors?|skipped|deselected)[\s,]*)+)\s*in\s+[\d.]+s", text)
    counts = {"passed": 0, "failed": 0, "errors": 0, "skipped": 0}
    if m:
        for num, kind in re.findall(r"(\d+)\s+(passed|failed|errors?|skipped)", m.group("body")):
            kind = "errors" if kind.startswith("error") else kind
            counts[kind] = int(num)
    collected_m = re.search(r"collected\s+(\d+)\s+item", text)
    collected = int(collected_m.group(1)) if collected_m else None
    if collected_only or (m is None and collected is not None):
        passed = exit_code == 0
        return VerificationRecord(
            Level.COLLECTION, "pytest-collection", passed,
            "collection only -- this is NOT evidence tests pass",
            {"collected": collected, "exit_code": exit_code})
    if m is None and exit_code != 0 and "error" in text.lower():
        return VerificationRecord(
            Level.EXECUTION, "pytest-execution", False,
            "pytest failed before a summary (collection/usage error)",
            {"collected": collected, "exit_code": exit_code, **counts})
    passed = exit_code == 0 and counts["failed"] == 0 and counts["errors"] == 0 \
        and (counts["passed"] > 0 or collected == 0)
    return VerificationRecord(
        Level.EXECUTION, "pytest-execution", passed,
        ("suite executed" if passed else "suite executed with failures/errors"),
        {"collected": collected, "exit_code": exit_code, **counts})


def require_level(record: VerificationRecord, minimum: Level, claim: str) -> None:
    if STRENGTH[record.level] < STRENGTH[minimum]:
        raise VerificationError(
            f"claim {claim!r} needs >= {minimum.value}; got {record.level.value} "
            f"({record.name}: {record.detail})")


@dataclass
class BenchmarkRun:
    name: str
    total: int
    passed: int
    records: list[VerificationRecord] = field(default_factory=list)

    @property
    def pass_rate(self) -> float:
        return round(self.passed / self.total, 4) if self.total else 0.0

    def check_regression(self, baseline_pass_rate: float) -> dict:
        return {"baseline": baseline_pass_rate, "current": self.pass_rate,
                "regressed": self.pass_rate < baseline_pass_rate,
                "delta": round(self.pass_rate - baseline_pass_rate, 4)}

    def to_dict(self) -> dict:
        return {"name": self.name, "total": self.total, "passed": self.passed,
                "pass_rate": self.pass_rate,
                "records": [r.to_dict() for r in self.records]}


def run_benchmark(name: str, tasks: list[dict]) -> BenchmarkRun:
    """Run checker-callable tasks: [{id, check: callable -> (bool, detail)}].

    Checkers run in-process and must be deterministic/side-effect-light;
    anything heavier belongs behind the sandbox runner (Phase 6).
    """
    records: list[VerificationRecord] = []
    passed = 0
    for task in tasks:
        try:
            ok, detail = task["check"]()
            ok = bool(ok)
        except Exception as exc:  # a crashing checker is a failed task, recorded
            ok, detail = False, f"checker raised {type(exc).__name__}: {exc}"
        passed += int(ok)
        records.append(VerificationRecord(
            Level.BENCHMARK, f"{name}:{task.get('id', '?')}", ok, detail))
    return BenchmarkRun(name=name, total=len(tasks), passed=passed, records=records)


def grade_security_detection(case: dict, answer: dict) -> dict:
    """Grade a supplied security finding against a trusted case, offline.

    A clean case has ``found=False``. Vulnerable cases specify a bug class,
    module, and function; accepted alternative classes can be listed in
    ``bug_class_also``. This grades claims, not whether evidence is true.
    """
    if not isinstance(case.get("found"), bool) or not isinstance(answer.get("found"), bool):
        raise ValueError("case and answer must contain a boolean found field")
    if not case["found"]:
        correct = not answer["found"]
        return {"strict": correct, "lenient": correct, "located": correct,
                "false_positive": answer["found"]}

    for key in ("bug_class", "module", "function"):
        if not isinstance(case.get(key), str) or not case[key].strip():
            raise ValueError(f"vulnerable case requires a non-empty {key}")
    alternatives = case.get("bug_class_also", [])
    if not isinstance(alternatives, list) or any(
        not isinstance(value, str) or not value.strip() for value in alternatives
    ):
        raise ValueError("bug_class_also must be a list of non-empty strings")
    found = answer["found"]
    matching_class = found and answer.get("bug_class") in [case["bug_class"], *alternatives]
    matching_module = found and answer.get("module") == case["module"]
    located = matching_module and answer.get("function") == case["function"]
    return {"strict": bool(matching_class and located),
            "lenient": bool(matching_class and matching_module),
            "located": bool(located), "false_positive": False}


class VerificationAdapter(Protocol):
    def detect(self, workspace: Path) -> bool: ...
    def discover_commands(self, workspace: Path) -> list[list[str]]: ...


class PythonVerificationAdapter:
    def detect(self, workspace: Path) -> bool:
        return any((workspace / name).exists() for name in ("pyproject.toml", "pytest.ini", "tests"))

    def discover_commands(self, workspace: Path) -> list[list[str]]:
        commands: list[list[str]] = []
        syntax_dirs = [name for name in ("src", "mordecai_core", "providers", "net_proxy", "self_mod", "voice", "tests")
                       if (workspace / name).is_dir()]
        if syntax_dirs:
            commands.append([sys.executable, "-m", "compileall", "-q", *syntax_dirs])
        if (workspace / "tests").is_dir():
            commands.append([sys.executable, "-m", "pytest", "-q", "tests"])
        return commands


class GradleVerificationAdapter:
    def detect(self, workspace: Path) -> bool:
        return any((workspace / name).is_file() for name in ("settings.gradle", "settings.gradle.kts", "build.gradle", "build.gradle.kts"))

    def discover_commands(self, workspace: Path) -> list[list[str]]:
        wrapper = workspace / ("gradlew.bat" if os.name == "nt" else "gradlew")
        if not wrapper.is_file():
            return []
        return [[str(wrapper), "test"]]


class JavaScriptVerificationAdapter:
    def detect(self, workspace: Path) -> bool:
        return (workspace / "package.json").is_file()

    def discover_commands(self, workspace: Path) -> list[list[str]]:
        return [["npm", "test", "--", "--runInBand"]]


class RustVerificationAdapter:
    def detect(self, workspace: Path) -> bool:
        return (workspace / "Cargo.toml").is_file()

    def discover_commands(self, workspace: Path) -> list[list[str]]:
        return [["cargo", "test"]]


class GoVerificationAdapter:
    def detect(self, workspace: Path) -> bool:
        return (workspace / "go.mod").is_file()

    def discover_commands(self, workspace: Path) -> list[list[str]]:
        return [["go", "test", "./..."]]


class JavaVerificationAdapter:
    def detect(self, workspace: Path) -> bool:
        return (workspace / "pom.xml").is_file() or (workspace / "build.gradle").is_file() or (workspace / "build.gradle.kts").is_file()

    def discover_commands(self, workspace: Path) -> list[list[str]]:
        if (workspace / "pom.xml").is_file():
            return [["mvn", "test"]]
        return []


class NativeBuildVerificationAdapter:
    def detect(self, workspace: Path) -> bool:
        return (workspace / "Makefile").is_file() or (workspace / "makefile").is_file()

    def discover_commands(self, workspace: Path) -> list[list[str]]:
        return [["make", "test"]]


class CMakeVerificationAdapter:
    def detect(self, workspace: Path) -> bool:
        return (workspace / "CMakeLists.txt").is_file()

    def discover_commands(self, workspace: Path) -> list[list[str]]:
        return [["cmake", "--build", "build"]]


VERIFICATION_ADAPTERS: tuple[VerificationAdapter, ...] = (
    PythonVerificationAdapter(), GradleVerificationAdapter(), JavaScriptVerificationAdapter(),
    RustVerificationAdapter(), GoVerificationAdapter(), JavaVerificationAdapter(),
    NativeBuildVerificationAdapter(), CMakeVerificationAdapter(),
)


def discover_project_verification(workspace: Path) -> list[tuple[str, list[str]]]:
    """Discover actual verification commands through concrete project adapters."""
    workspace = workspace.resolve()
    commands: list[tuple[str, list[str]]] = []
    name_by_adapter = {
        PythonVerificationAdapter: "python",
        GradleVerificationAdapter: "gradle",
        JavaScriptVerificationAdapter: "javascript",
        RustVerificationAdapter: "rust",
        GoVerificationAdapter: "go",
        CMakeVerificationAdapter: "cmake",
        JavaVerificationAdapter: "java",
        NativeBuildVerificationAdapter: "native",
    }
    for adapter in VERIFICATION_ADAPTERS:
        if not adapter.detect(workspace):
            continue
        family = name_by_adapter[type(adapter)]
        for index, argv in enumerate(adapter.discover_commands(workspace), start=1):
            suffix = "syntax" if family == "python" and index == 1 else "test" if family != "cmake" else "build"
            commands.append((f"{family}-{suffix}", argv))
    return commands


def syntax_check_python(source: str) -> VerificationRecord:
    try:
        compile(source, "<mordecai-syntax-check>", "exec")
        return VerificationRecord(Level.SYNTAX, "python-syntax", True, "compiles")
    except SyntaxError as exc:
        return VerificationRecord(Level.SYNTAX, "python-syntax", False, str(exc))
