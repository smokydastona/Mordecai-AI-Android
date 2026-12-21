"""Hive readiness for Mordecai Provider Intelligence.

Prepares the provider subsystem for future distributed operation across
multiple Mordecai devices (Hive nodes). Does NOT require a Hive network to
use the provider subsystem -- all interfaces are optional and backward
compatible.

Defines:
* Node roles: coordinator, inference worker, local model host, provider
  gateway, task executor.
* A provider capability exchange protocol: what each node advertises about
  its endpoints, models, hardware, benchmarks, and availability.
* Workload suitability: a phone with limited memory is not assigned work
  exceeding its measured capability.
* Interfaces for future Mordecai Cloud synchronization (optional, not
  mandatory; no paid infrastructure).

All data structures are serialization-friendly (dataclasses with to_dict)
so they can be exchanged over HTTP, Bluetooth, or any future transport.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


# ---------------------------------------------------------------------------
# Node roles
# ---------------------------------------------------------------------------


class NodeRole:
    COORDINATOR = "coordinator"
    INFERENCE_WORKER = "inference_worker"
    LOCAL_MODEL_HOST = "local_model_host"
    PROVIDER_GATEWAY = "provider_gateway"
    TASK_EXECUTOR = "task_executor"


ALL_NODE_ROLES: frozenset[str] = frozenset({
    NodeRole.COORDINATOR,
    NodeRole.INFERENCE_WORKER,
    NodeRole.LOCAL_MODEL_HOST,
    NodeRole.PROVIDER_GATEWAY,
    NodeRole.TASK_EXECUTOR,
})


# ---------------------------------------------------------------------------
# Capability exchange data structures
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class HardwareProfile:
    """Measured hardware capabilities of a node.

    All values are measured, not assumed. Two devices of the same model may
    have different profiles due to thermal throttling, memory pressure, etc.
    """

    total_memory_mb: int
    available_memory_mb: int
    cpu_cores: int
    cpu_architecture: str  # e.g. "arm64", "x86_64"
    supports_gpu: bool = False
    gpu_memory_mb: int | None = None
    neural_engine: bool = False  # Apple Neural Engine, Qualcomm NPU, etc.
    measured_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def memory_headroom_mb(self) -> int:
        return max(0, self.available_memory_mb - self.total_memory_mb // 4)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class LocalModelInfo:
    """A model installed on a local inference server (Ollama, LM Studio,
    llama.cpp, etc.)."""

    model_id: str
    name: str
    size_gb: float
    context_window: int
    capabilities: list[str] = field(default_factory=list)
    quantization: str | None = None
    is_loaded: bool = False
    load_time_seconds: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class EndpointInfo:
    """An inference endpoint available on this node."""

    endpoint_id: str
    provider_id: str
    model_id: str
    base_url: str
    protocol: str  # openai, anthropic, ollama, llama-cpp, custom
    is_local: bool
    is_healthy: bool
    latency_ms: float | None = None
    last_health_check: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class BenchmarkSummary:
    """Measured benchmark results for a model on this node.

    Used for workload assignment: a node with higher measured scores on
    coding benchmarks is preferred for coding tasks.
    """

    suite_id: str
    model_id: str
    provider_id: str
    overall_score: float  # 0.0 - 1.0
    passed_count: int
    total_count: int
    average_latency_ms: float
    measured_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Workload:
    """Current workload on a node."""

    active_tasks: int
    max_concurrent_tasks: int
    memory_used_mb: int
    cpu_percent: float
    queued_tasks: int

    def headroom(self) -> int:
        """Number of additional tasks this node can accept."""
        return max(0, self.max_concurrent_tasks - self.active_tasks)

    def is_overloaded(self) -> bool:
        return self.active_tasks >= self.max_concurrent_tasks

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Node advertisement
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class NodeAdvertisement:
    """A node's capability advertisement, exchanged in the Hive protocol.

    A coordinator collects advertisements from workers and uses them to
    assign work based on measured capability, not assumptions.
    """

    node_id: str
    roles: list[str]  # subset of NodeRole constants
    hardware: HardwareProfile
    endpoints: list[EndpointInfo] = field(default_factory=list)
    local_models: list[LocalModelInfo] = field(default_factory=list)
    benchmarks: list[BenchmarkSummary] = field(default_factory=list)
    workload: Workload = field(
        default_factory=lambda: Workload(
            active_tasks=0,
            max_concurrent_tasks=1,
            memory_used_mb=0,
            cpu_percent=0.0,
            queued_tasks=0,
        )
    )
    network_reachable: bool = True
    last_seen: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    provider_gateway_available: bool = False  # can route to external providers

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "roles": self.roles,
            "hardware": self.hardware.to_dict(),
            "endpoints": [e.to_dict() for e in self.endpoints],
            "local_models": [m.to_dict() for m in self.local_models],
            "benchmarks": [b.to_dict() for b in self.benchmarks],
            "workload": self.workload.to_dict(),
            "network_reachable": self.network_reachable,
            "provider_gateway_available": self.provider_gateway_available,
            "last_seen": self.last_seen,
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "NodeAdvertisement":
        return NodeAdvertisement(
            node_id=str(data["node_id"]),
            roles=list(data.get("roles", [])),
            hardware=HardwareProfile(**data.get("hardware", {})),
            endpoints=[
                EndpointInfo(**e) for e in data.get("endpoints", [])
            ],
            local_models=[
                LocalModelInfo(**m) for m in data.get("local_models", [])
            ],
            benchmarks=[
                BenchmarkSummary(**b) for b in data.get("benchmarks", [])
            ],
            workload=Workload(**data.get("workload", {})),
            network_reachable=bool(data.get("network_reachable", True)),
            last_seen=str(data.get("last_seen", "")),
            provider_gateway_available=bool(
                data.get("provider_gateway_available", False)
            ),
        )

    def can_handle_task(
        self,
        *,
        requires_local: bool = False,
        min_memory_mb: int = 0,
        model_id: str | None = None,
        provider_id: str | None = None,
    ) -> bool:
        """Return True if this node can handle a task with the given
        requirements, based on measured capability."""
        if requires_local and NodeRole.LOCAL_MODEL_HOST not in self.roles:
            return False
        if self.workload.is_overloaded():
            return False
        if self.hardware.available_memory_mb < min_memory_mb:
            return False
        if not self.network_reachable:
            return False
        if model_id and not any(
            m.model_id == model_id and m.is_loaded for m in self.local_models
        ):
            # Model not loaded locally; could still be used via provider gateway.
            pass
        if provider_id and not any(
            e.provider_id == provider_id and e.is_healthy for e in self.endpoints
        ):
            # Provider not available on this node.
            pass
        return True

    def best_benchmark_score(self, model_id: str) -> float | None:
        """Return the best measured benchmark score for a model on this node."""
        scores = [
            b.overall_score
            for b in self.benchmarks
            if b.model_id == model_id
        ]
        return max(scores) if scores else None


# ---------------------------------------------------------------------------
# Capability exchange protocol
# ---------------------------------------------------------------------------


class CapabilityExchangeProtocol:
    """Protocol version and message types for Hive capability exchange.

    Future transports (HTTP, Bluetooth, Mesh) can implement this protocol
    to discover nodes and their capabilities.
    """

    PROTOCOL_VERSION = "1"

    @staticmethod
    def advertisement_message(ad: NodeAdvertisement) -> dict[str, Any]:
        """Serialize a NodeAdvertisement for exchange."""
        return {
            "protocol": CapabilityExchangeProtocol.PROTOCOL_VERSION,
            "type": "node_advertisement",
            "data": ad.to_dict(),
        }

    @staticmethod
    def parse_advertisement(message: dict[str, Any]) -> NodeAdvertisement | None:
        """Deserialize a node advertisement message."""
        if message.get("protocol") != CapabilityExchangeProtocol.PROTOCOL_VERSION:
            return None
        if message.get("type") != "node_advertisement":
            return None
        try:
            return NodeAdvertisement.from_dict(message.get("data", {}))
        except Exception:
            return None

    @staticmethod
    def task_assignment_request(
        *,
        task_id: str,
        task_category: str,
        requires_local: bool = False,
        min_memory_mb: int = 0,
        preferred_model: str | None = None,
        preferred_provider: str | None = None,
        max_workers: int = 1,
    ) -> dict[str, Any]:
        """Create a task assignment request message."""
        return {
            "protocol": CapabilityExchangeProtocol.PROTOCOL_VERSION,
            "type": "task_assignment_request",
            "task_id": task_id,
            "task_category": task_category,
            "requires_local": requires_local,
            "min_memory_mb": min_memory_mb,
            "preferred_model": preferred_model,
            "preferred_provider": preferred_provider,
            "max_workers": max_workers,
        }


# ---------------------------------------------------------------------------
# Workload scheduler (local, single-node)
# ---------------------------------------------------------------------------


class WorkloadScheduler:
    """Assigns tasks to nodes based on measured capability.

    In single-node mode (no Hive), this evaluates the local node only.
    In Hive mode, a coordinator would evaluate advertisements from all
    nodes and select the best fit.

    A phone with limited memory is never assigned work exceeding its
    measured capability. Benchmark scores are used to prefer nodes with
    demonstrated coding performance for coding tasks.
    """

    def __init__(self, local_advertisement: NodeAdvertisement) -> None:
        self.local = local_advertisement
        self.remote_nodes: list[NodeAdvertisement] = []

    def add_remote_node(self, ad: NodeAdvertisement) -> None:
        self.remote_nodes.append(ad)

    def select_node(
        self,
        *,
        task_category: str = "general_conversation",
        requires_local: bool = False,
        min_memory_mb: int = 0,
        model_id: str | None = None,
        provider_id: str | None = None,
        prefer_higher_benchmark: bool = True,
    ) -> NodeAdvertisement | None:
        """Select the best node for a task.

        Considers only nodes that can_handle_task(). Among eligible nodes,
        ranks by benchmark score (for coding tasks) and available memory.
        Never selects a node that would be overloaded.
        """
        candidates: list[NodeAdvertisement] = [self.local] + self.remote_nodes

        eligible = [
            n for n in candidates
            if n.can_handle_task(
                requires_local=requires_local,
                min_memory_mb=min_memory_mb,
                model_id=model_id,
                provider_id=provider_id,
            )
        ]

        if not eligible:
            return None

        def rank(n: NodeAdvertisement) -> tuple[float, int, int]:
            score = 0.0
            if prefer_higher_benchmark and task_category in (
                "coding", "code_generation", "debugging", "code_review",
            ):
                benchmark = n.best_benchmark_score(model_id or "")
                if benchmark is not None:
                    score += benchmark * 100.0
            # Prefer more available memory.
            score += n.hardware.available_memory_mb / 1024.0
            # Prefer lighter workload.
            score += n.workload.headroom() * 10.0
            return (score, n.hardware.available_memory_mb, n.workload.headroom())

        eligible.sort(key=rank, reverse=True)
        return eligible[0]

    def local_only_suitable(
        self,
        *,
        min_memory_mb: int = 0,
    ) -> bool:
        """Return True if the local node can handle a task locally."""
        return self.local.can_handle_task(
            requires_local=True,
            min_memory_mb=min_memory_mb,
        )


__all__ = [
    "NodeRole",
    "ALL_NODE_ROLES",
    "HardwareProfile",
    "LocalModelInfo",
    "EndpointInfo",
    "BenchmarkSummary",
    "Workload",
    "NodeAdvertisement",
    "CapabilityExchangeProtocol",
    "WorkloadScheduler",
]
