"""Tests for mordecai_core.hive_readiness.

Deterministic tests; no network or external provider.
"""

import pytest

from mordecai_core.hive_readiness import (
    ALL_NODE_ROLES,
    BenchmarkSummary,
    CapabilityExchangeProtocol,
    EndpointInfo,
    HardwareProfile,
    LocalModelInfo,
    NodeAdvertisement,
    NodeRole,
    Workload,
    WorkloadScheduler,
)


# ---------------------------------------------------------------------------
# Node roles
# ---------------------------------------------------------------------------


def test_node_roles():
    expected = {
        "coordinator", "inference_worker", "local_model_host",
        "provider_gateway", "task_executor",
    }
    assert ALL_NODE_ROLES == expected


# ---------------------------------------------------------------------------
# HardwareProfile
# ---------------------------------------------------------------------------


def test_hardware_profile():
    hw = HardwareProfile(
        total_memory_mb=8192,
        available_memory_mb=4096,
        cpu_cores=8,
        cpu_architecture="arm64",
        supports_gpu=True,
        gpu_memory_mb=4096,
        neural_engine=True,
    )
    assert hw.total_memory_mb == 8192
    assert hw.available_memory_mb == 4096
    assert hw.memory_headroom_mb() == 4096 - 8192 // 4  # 2048
    d = hw.to_dict()
    assert d["cpu_architecture"] == "arm64"


def test_hardware_profile_memory_headroom():
    hw = HardwareProfile(
        total_memory_mb=4096, available_memory_mb=1000,
        cpu_cores=4, cpu_architecture="x86_64",
    )
    # headroom = max(0, 1000 - 1024) = 0
    assert hw.memory_headroom_mb() == 0


# ---------------------------------------------------------------------------
# LocalModelInfo
# ---------------------------------------------------------------------------


def test_local_model_info():
    model = LocalModelInfo(
        model_id="llama3.1",
        name="Llama 3.1",
        size_gb=4.5,
        context_window=8192,
        capabilities=["chat", "tools"],
        quantization="Q4_K_M",
        is_loaded=True,
    )
    assert model.model_id == "llama3.1"
    assert model.is_loaded is True
    d = model.to_dict()
    assert d["size_gb"] == 4.5


# ---------------------------------------------------------------------------
# EndpointInfo
# ---------------------------------------------------------------------------


def test_endpoint_info():
    ep = EndpointInfo(
        endpoint_id="ep-1",
        provider_id="ollama",
        model_id="llama3.1",
        base_url="http://127.0.0.1:11434",
        protocol="ollama",
        is_local=True,
        is_healthy=True,
        latency_ms=45.0,
    )
    assert ep.is_local is True
    assert ep.is_healthy is True
    d = ep.to_dict()
    assert d["protocol"] == "ollama"


# ---------------------------------------------------------------------------
# BenchmarkSummary
# ---------------------------------------------------------------------------


def test_benchmark_summary():
    b = BenchmarkSummary(
        suite_id="coding-benchmark-v1",
        model_id="codestral",
        provider_id="local-ollama",
        overall_score=0.85,
        passed_count=8,
        total_count=9,
        average_latency_ms=2500.0,
        measured_at="2024-01-01T00:00:00+00:00",
    )
    assert b.overall_score == 0.85
    assert b.passed_count == 8
    d = b.to_dict()
    assert d["suite_id"] == "coding-benchmark-v1"


# ---------------------------------------------------------------------------
# Workload
# ---------------------------------------------------------------------------


def test_workload_headroom():
    w = Workload(
        active_tasks=2, max_concurrent_tasks=5,
        memory_used_mb=2048, cpu_percent=45.0, queued_tasks=1,
    )
    assert w.headroom() == 3
    assert w.is_overloaded() is False

    w2 = Workload(
        active_tasks=5, max_concurrent_tasks=5,
        memory_used_mb=3072, cpu_percent=90.0, queued_tasks=0,
    )
    assert w2.headroom() == 0
    assert w2.is_overloaded() is True


# ---------------------------------------------------------------------------
# NodeAdvertisement
# ---------------------------------------------------------------------------


def test_node_advertisement():
    hw = HardwareProfile(
        total_memory_mb=8192, available_memory_mb=6144,
        cpu_cores=8, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="node-1",
        roles=[NodeRole.INFERENCE_WORKER, NodeRole.LOCAL_MODEL_HOST],
        hardware=hw,
        provider_gateway_available=True,
    )
    assert ad.node_id == "node-1"
    assert NodeRole.INFERENCE_WORKER in ad.roles
    assert ad.provider_gateway_available is True
    assert ad.can_handle_task(requires_local=True, min_memory_mb=1000) is True
    assert ad.can_handle_task(requires_local=True, min_memory_mb=7000) is False

    d = ad.to_dict()
    assert d["node_id"] == "node-1"
    assert d["hardware"]["total_memory_mb"] == 8192


def test_node_advertisement_from_dict():
    hw = HardwareProfile(
        total_memory_mb=8192, available_memory_mb=6144,
        cpu_cores=8, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="node-1",
        roles=[NodeRole.COORDINATOR],
        hardware=hw,
    )
    d = ad.to_dict()
    restored = NodeAdvertisement.from_dict(d)
    assert restored.node_id == "node-1"
    assert restored.hardware.total_memory_mb == 8192
    assert restored.roles == ["coordinator"]


def test_node_advertisement_overloaded():
    hw = HardwareProfile(
        total_memory_mb=8192, available_memory_mb=6144,
        cpu_cores=8, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="node-1",
        roles=[NodeRole.INFERENCE_WORKER],
        hardware=hw,
        workload=Workload(
            active_tasks=5, max_concurrent_tasks=5,
            memory_used_mb=4096, cpu_percent=95.0, queued_tasks=0,
        ),
    )
    assert ad.can_handle_task() is False  # overloaded


def test_node_advertisement_unreachable():
    hw = HardwareProfile(
        total_memory_mb=8192, available_memory_mb=6144,
        cpu_cores=8, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="node-1",
        roles=[NodeRole.INFERENCE_WORKER],
        hardware=hw,
        network_reachable=False,
    )
    assert ad.can_handle_task() is False  # not reachable


# ---------------------------------------------------------------------------
# CapabilityExchangeProtocol
# ---------------------------------------------------------------------------


def test_protocol_advertisement_message():
    hw = HardwareProfile(
        total_memory_mb=4096, available_memory_mb=2048,
        cpu_cores=4, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="node-1", roles=[NodeRole.TASK_EXECUTOR],
        hardware=hw,
    )
    msg = CapabilityExchangeProtocol.advertisement_message(ad)
    assert msg["protocol"] == "1"
    assert msg["type"] == "node_advertisement"
    assert msg["data"]["node_id"] == "node-1"


def test_protocol_parse_advertisement():
    hw = HardwareProfile(
        total_memory_mb=4096, available_memory_mb=2048,
        cpu_cores=4, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="node-1", roles=[NodeRole.TASK_EXECUTOR],
        hardware=hw,
    )
    msg = CapabilityExchangeProtocol.advertisement_message(ad)
    restored = CapabilityExchangeProtocol.parse_advertisement(msg)
    assert restored is not None
    assert restored.node_id == "node-1"

    # Wrong protocol version.
    bad_msg = dict(msg)
    bad_msg["protocol"] = "2"
    assert CapabilityExchangeProtocol.parse_advertisement(bad_msg) is None

    # Wrong type.
    bad_msg2 = dict(msg)
    bad_msg2["type"] = "wrong_type"
    assert CapabilityExchangeProtocol.parse_advertisement(bad_msg2) is None


def test_protocol_task_assignment_request():
    req = CapabilityExchangeProtocol.task_assignment_request(
        task_id="task-1",
        task_category="coding",
        requires_local=True,
        min_memory_mb=2048,
        preferred_model="codestral",
        max_workers=2,
    )
    assert req["task_id"] == "task-1"
    assert req["task_category"] == "coding"
    assert req["requires_local"] is True
    assert req["min_memory_mb"] == 2048


# ---------------------------------------------------------------------------
# WorkloadScheduler
# ---------------------------------------------------------------------------


def test_scheduler_select_local():
    hw = HardwareProfile(
        total_memory_mb=8192, available_memory_mb=6144,
        cpu_cores=8, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="local-node",
        roles=[NodeRole.INFERENCE_WORKER, NodeRole.LOCAL_MODEL_HOST],
        hardware=hw,
    )
    scheduler = WorkloadScheduler(ad)
    selected = scheduler.select_node(
        task_category="coding",
        requires_local=True,
        min_memory_mb=1000,
    )
    assert selected is not None
    assert selected.node_id == "local-node"


def test_scheduler_no_eligible_node():
    hw = HardwareProfile(
        total_memory_mb=4096, available_memory_mb=100,
        cpu_cores=2, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="local-node",
        roles=[NodeRole.INFERENCE_WORKER],
        hardware=hw,
        workload=Workload(
            active_tasks=5, max_concurrent_tasks=5,
            memory_used_mb=4000, cpu_percent=99.0, queued_tasks=0,
        ),
    )
    scheduler = WorkloadScheduler(ad)
    selected = scheduler.select_node(requires_local=True, min_memory_mb=500)
    assert selected is None  # no memory, overloaded


def test_scheduler_remote_node_better_benchmark():
    local_hw = HardwareProfile(
        total_memory_mb=4096, available_memory_mb=1024,
        cpu_cores=4, cpu_architecture="arm64",
    )
    local_ad = NodeAdvertisement(
        node_id="local",
        roles=[NodeRole.INFERENCE_WORKER, NodeRole.LOCAL_MODEL_HOST],
        hardware=local_hw,
        benchmarks=[
            BenchmarkSummary(
                suite_id="cb-v1", model_id="codestral",
                provider_id="local", overall_score=0.5,
                passed_count=4, total_count=9,
                average_latency_ms=5000.0,
                measured_at="2024-01-01T00:00:00+00:00",
            )
        ],
    )
    remote_hw = HardwareProfile(
        total_memory_mb=16384, available_memory_mb=12288,
        cpu_cores=16, cpu_architecture="arm64",
    )
    remote_ad = NodeAdvertisement(
        node_id="remote",
        roles=[NodeRole.INFERENCE_WORKER, NodeRole.LOCAL_MODEL_HOST],
        hardware=remote_hw,
        benchmarks=[
            BenchmarkSummary(
                suite_id="cb-v1", model_id="codestral",
                provider_id="remote", overall_score=0.9,
                passed_count=8, total_count=9,
                average_latency_ms=1000.0,
                measured_at="2024-01-01T00:00:00+00:00",
            )
        ],
    )

    scheduler = WorkloadScheduler(local_ad)
    scheduler.add_remote_node(remote_ad)
    selected = scheduler.select_node(
        task_category="coding",
        model_id="codestral",
        prefer_higher_benchmark=True,
    )
    # Remote node has better benchmark + more memory, should be selected.
    assert selected is not None
    assert selected.node_id == "remote"


def test_scheduler_local_only_suitable():
    hw = HardwareProfile(
        total_memory_mb=8192, available_memory_mb=6144,
        cpu_cores=8, cpu_architecture="arm64",
    )
    ad = NodeAdvertisement(
        node_id="local-node",
        roles=[NodeRole.LOCAL_MODEL_HOST],
        hardware=hw,
    )
    scheduler = WorkloadScheduler(ad)
    assert scheduler.local_only_suitable(min_memory_mb=1000) is True
    assert scheduler.local_only_suitable(min_memory_mb=7000) is False
