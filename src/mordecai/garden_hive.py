from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from mordecai.config import Settings
from mordecai.proxy import SafeHttpClient
from mordecai_core.tool_registry import ToolValidationFailure


READ_ONLY_TASKS = frozenset({
    "collect_telemetry",
    "health_check",
    "service_status",
    "diagnostics",
})


def _normalize_node_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ToolValidationFailure("Hive node URL must be an HTTP(S) URL with a hostname.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ToolValidationFailure("Hive node URL cannot contain credentials, query parameters, or fragments.")
    return url.rstrip("/")


class GardenHiveService:
    """Small, read-only greenhouse hive aggregator.

    Nodes are explicitly configured. Supported tasks only read health or
    telemetry endpoints; actuator, firmware, reboot, and configuration tasks
    are rejected before any network request.
    """

    def __init__(self, settings: Settings, proxy: SafeHttpClient) -> None:
        self.settings = settings
        self.proxy = proxy
        self.node_urls = tuple(_normalize_node_url(url) for url in settings.garden_hive_node_urls)
        self.allowed_tasks = frozenset(settings.garden_hive_allowed_task_types) & READ_ONLY_TASKS

    def is_configured(self) -> bool:
        return bool(self.node_urls)

    async def discover(self) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        for node_url in self.node_urls:
            try:
                payload = await self.proxy.request_json("GET", f"{node_url}/health")
                nodes.append({"url": node_url, "reachable": True, "health": payload})
            except Exception as exc:
                nodes.append({"url": node_url, "reachable": False, "error": str(exc)})
        return {"node_count": len(nodes), "nodes": nodes}

    async def collect_telemetry(self) -> dict[str, Any]:
        return await self._collect("collect_telemetry", "/api/garden/state")

    async def run_read_only_task(self, task_type: str) -> dict[str, Any]:
        task_type = task_type.strip()
        if task_type not in READ_ONLY_TASKS:
            raise ToolValidationFailure(
                "Unsupported hive task. Allowed tasks: " + ", ".join(sorted(READ_ONLY_TASKS))
            )
        if task_type not in self.allowed_tasks:
            raise ToolValidationFailure(f"Hive task '{task_type}' is not enabled in configuration.")
        path = {
            "collect_telemetry": "/api/garden/state",
            "health_check": "/health",
            "service_status": "/api/garden/summary",
            "diagnostics": "/api/garden/summary",
        }[task_type]
        return await self._collect(task_type, path)

    async def _collect(self, task_type: str, path: str) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        for node_url in self.node_urls:
            try:
                payload = await self.proxy.request_json("GET", f"{node_url}{path}")
                results.append({"url": node_url, "status": "verified", "payload": payload})
            except Exception as exc:
                results.append({"url": node_url, "status": "blocked", "error": str(exc)})
        return {
            "task_type": task_type,
            "node_count": len(results),
            "verified_count": sum(item["status"] == "verified" for item in results),
            "results": results,
        }
