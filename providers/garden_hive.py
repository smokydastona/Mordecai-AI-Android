from __future__ import annotations

from mordecai.config import Settings
from mordecai.garden_hive import GardenHiveService, READ_ONLY_TASKS
from mordecai_core.tool_registry import ToolManifest


class GardenHiveToolProvider:
    def __init__(self, service: GardenHiveService) -> None:
        self.service = service

    def tools(self) -> list[tuple[ToolManifest, object]]:
        return [
            (
                ToolManifest(
                    tool="garden.hive_discover",
                    provider="provider.garden-hive",
                    permissions=("network", "garden-hive"),
                    description="Discover configured greenhouse hive nodes using read-only health checks.",
                    output_schema={"node_count": "integer", "nodes": "array"},
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.discover,
            ),
            (
                ToolManifest(
                    tool="garden.hive_collect_telemetry",
                    provider="provider.garden-hive",
                    permissions=("network", "garden-hive"),
                    description="Collect greenhouse telemetry from configured nodes without changing state.",
                    output_schema={"task_type": "string", "node_count": "integer", "results": "array"},
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.collect_telemetry,
            ),
            (
                ToolManifest(
                    tool="garden.hive_submit_read_only_task",
                    provider="provider.garden-hive",
                    permissions=("network", "garden-hive"),
                    description="Run one allowlisted read-only task across configured greenhouse nodes.",
                    input_schema={"task_type": "string"},
                    output_schema={"task_type": "string", "node_count": "integer", "results": "array"},
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.run_read_only_task,
            ),
        ]
