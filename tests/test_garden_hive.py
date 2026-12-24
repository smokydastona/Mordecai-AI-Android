import asyncio

from mordecai.config import Settings
from mordecai.garden_hive import GardenHiveService


class FakeHiveProxy:
    def __init__(self):
        self.calls = []

    async def request_json(self, method, url, headers=None):
        self.calls.append((method, url))
        if url.endswith("/health"):
            return {"status": "ok"}
        return {"mode": "AUTO", "safe_mode": False, "air_temperature": 24.0}


def test_hive_discovery_and_read_only_tasks(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        garden_hive_node_urls=["http://node-a.local", "http://node-b.local"],
    )
    service = GardenHiveService(settings, FakeHiveProxy())

    discovered = asyncio.run(service.discover())
    assert discovered["node_count"] == 2
    assert all(node["reachable"] for node in discovered["nodes"])

    telemetry = asyncio.run(service.run_read_only_task("collect_telemetry"))
    assert telemetry["verified_count"] == 2
    assert telemetry["results"][0]["payload"]["mode"] == "AUTO"


def test_hive_rejects_mutating_task(tmp_path):
    settings = Settings(workspace_dir=tmp_path, garden_hive_node_urls=["http://node.local"])
    service = GardenHiveService(settings, FakeHiveProxy())

    try:
        asyncio.run(service.run_read_only_task("reboot"))
    except Exception as exc:
        assert "Unsupported hive task" in str(exc)
    else:
        raise AssertionError("mutating task was accepted")
