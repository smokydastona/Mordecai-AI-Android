import asyncio

from mordecai.engineering.agent_service import build_engineering_service
from mordecai.engineering.remote_client import RemoteClient
from mordecai.engineering.remote_worker import RemoteWorkerServer
from mordecai.engineering.sandbox import ExecutionPolicy


def test_remote_worker_pair_submit_status_and_revoke(tmp_path):
    policy = ExecutionPolicy(workspace=tmp_path, network_allowed=False)
    service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    server = RemoteWorkerServer(
        service,
        tmp_path / "worker-auth",
        "pair-secret",
        approve_pairing=lambda worker_id: bool(worker_id),
    )
    base_url = server.start()
    client = RemoteClient(state_dir=tmp_path / "remote-client")

    try:
        host = client.pair_with_host(
            base_url,
            "pair-secret",
            approve_on_host=lambda: True,
        )
        assert host.host_id

        remote_task = client.submit_task(host.host_id, "inspect repository", idempotency_key="inspect-1")
        repeated = client.submit_task(host.host_id, "inspect repository", idempotency_key="inspect-1")
        assert repeated.task_id == remote_task.task_id

        status = client.get_task_status(remote_task.task_id)
        assert status.status in {"submitted", "running", "paused", "completed", "failed", "blocked", "cancelled"}

        checkpoint = client.fetch_checkpoint(remote_task.task_id)
        assert checkpoint["task_id"] == remote_task.task_id

        restored = RemoteClient(state_dir=tmp_path / "restored-client")
        assert not restored.hosts

        server.auth.revoke(host.host_id)
        try:
            client.get_task_status(remote_task.task_id)
        except RuntimeError as exc:
            assert "revoked" in str(exc).lower()
        else:
            raise AssertionError("revoked worker token was accepted")
    finally:
        server.stop()


def test_remote_worker_discovery_and_persisted_task_ownership(tmp_path):
    policy = ExecutionPolicy(workspace=tmp_path, network_allowed=False)
    service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    server = RemoteWorkerServer(
        service,
        tmp_path / "worker-auth",
        "pair-secret",
        approve_pairing=lambda worker_id: bool(worker_id),
        discovery_port=9876,
    )
    base_url = server.start()
    client = RemoteClient()

    try:
        host = client.pair_with_host(base_url, "pair-secret", approve_on_host=lambda: True)
        remote_task = client.submit_task(host.host_id, "inspect repository", idempotency_key="persist-1")
        assert server.task_owners[remote_task.task_id] == host.host_id

        restarted = RemoteWorkerServer(
            service,
            tmp_path / "worker-auth",
            "pair-secret",
            approve_pairing=lambda worker_id: bool(worker_id),
            discovery_port=None,
        )
        assert restarted.task_owners.get(remote_task.task_id) == host.host_id
        restarted.httpd.server_close()
    finally:
        server.stop()


def test_remote_worker_requires_host_approval(tmp_path):
    policy = ExecutionPolicy(workspace=tmp_path, network_allowed=False)
    service = build_engineering_service(tmp_path, tmp_path / "state", policy)
    server = RemoteWorkerServer(
        service,
        tmp_path / "worker-auth",
        "pair-secret",
        approve_pairing=lambda worker_id: False,
    )
    base_url = server.start()
    client = RemoteClient()

    try:
        try:
            client.pair_with_host(base_url, "pair-secret", approve_on_host=lambda: True)
        except RuntimeError as exc:
            assert "host approval" in str(exc).lower()
        else:
            raise AssertionError("worker pair was approved without explicit host approval")
    finally:
        server.stop()
