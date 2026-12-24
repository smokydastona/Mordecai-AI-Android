from __future__ import annotations

from mordecai.config import Settings
from mordecai.greenhouse import GreenhouseControllerService
from mordecai_core.tool_registry import PermissionDenied, ToolManifest


class GreenhouseToolProvider:
    """Mordecai provider exposing greenhouse controller tools.

    Integrates with the Mini Greenhouse Controller (Solar-LORA-Greenhouse-Automation)
    via its documented local HTTP API surface.
    """

    def __init__(self, service: GreenhouseControllerService, settings: Settings) -> None:
        self.service = service
        self.settings = settings

    def tools(self) -> list[tuple[ToolManifest, object]]:
        return [
            (
                ToolManifest(
                    tool="greenhouse.get_state",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Read the full greenhouse controller state snapshot.",
                    output_schema={
                        "mode": "string",
                        "safe_mode": "boolean",
                        "reset_reason": "string",
                        "crop_profile": "string",
                        "crop_status": "string",
                        "air_temperature": "number",
                        "humidity": "number",
                        "vpd": "number",
                        "dew_point": "number",
                        "frost_risk": "boolean",
                        "battery_percent": "number",
                        "battery_voltage": "number",
                        "health_score": "number",
                        "power_budget": "object",
                        "manual_override": "boolean",
                        "oled_idle_mode": "string",
                        "oled_sleep": "boolean",
                        "actuator_vent": "boolean",
                        "actuator_fan": "boolean",
                        "actuator_defogger": "boolean",
                        "actuator_grow_light": "boolean",
                        "actuator_circulation": "boolean",
                        "connectivity": "object",
                        "storage_status": "object",
                        "last_remote_command": "object",
                        "lora": "object",
                        "uptime": "integer",
                    },
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.get_state,
            ),
            (
                ToolManifest(
                    tool="greenhouse.get_state_summary",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Return a concise greenhouse state summary for dashboards.",
                    output_schema={
                        "mode": "string",
                        "safe_mode": "boolean",
                        "temperature": "number",
                        "humidity": "number",
                        "battery_percent": "number",
                        "uptime_minutes": "integer",
                        "power_budget": "object",
                        "manual_override": "boolean",
                        "health_score": "number",
                    },
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.get_state_summary,
            ),
            (
                ToolManifest(
                    tool="greenhouse.get_actuators",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Read current actuator state (vents, fans, lights).",
                    output_schema={
                        "vent": "boolean",
                        "fan": "boolean",
                        "defogger": "boolean",
                        "grow_light": "boolean",
                        "circulation": "boolean",
                    },
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.get_actuators,
            ),
            (
                ToolManifest(
                    tool="greenhouse.get_manual_override",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Check manual override status.",
                    output_schema={"enabled": "boolean", "overridden_outputs": "array"},
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.get_manual_override,
            ),
            (
                ToolManifest(
                    tool="greenhouse.get_climate_settings",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Read active climate threshold profile.",
                    output_schema={
                        "profile_name": "string",
                        "temperature_high": "number",
                        "temperature_low": "number",
                        "humidity_high": "number",
                        "humidity_low": "number",
                        "override_active": "boolean",
                    },
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.get_climate_settings,
            ),
            (
                ToolManifest(
                    tool="greenhouse.get_wifi_scan",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Scan nearby Wi-Fi APs for onboarding.",
                    output_schema={"access_points": "array"},
                    risk_level="low",
                    confirmation_policy="never",
                    safe_mode_behavior="read-only",
                    sandbox_profile="networked",
                ),
                self.service.get_wifi_scan,
            ),
            (
                ToolManifest(
                    tool="greenhouse.set_mode",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Set controller mode (AUTO, OPEN, CLOSED).",
                    input_schema={"mode": "string"},
                    output_schema={"status": "string", "result": "string"},
                    risk_level="moderate",
                    confirmation_policy="always",
                    safe_mode_behavior="deny",
                    sandbox_profile="networked",
                ),
                self.set_mode,
            ),
            (
                ToolManifest(
                    tool="greenhouse.set_manual_override",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Enable or release manual output override.",
                    input_schema={"enabled": "boolean"},
                    output_schema={"status": "string"},
                    risk_level="moderate",
                    confirmation_policy="always",
                    safe_mode_behavior="deny",
                    sandbox_profile="networked",
                ),
                self.set_manual_override,
            ),
            (
                ToolManifest(
                    tool="greenhouse.set_climate_settings",
                    provider="provider.greenhouse",
                    permissions=("network", "greenhouse-controller"),
                    description="Save climate threshold override (requires confirmation).",
                    input_schema={"profile": "object"},
                    output_schema={"status": "string"},
                    risk_level="moderate",
                    confirmation_policy="always",
                    safe_mode_behavior="deny",
                    sandbox_profile="networked",
                ),
                self.set_climate_settings,
            ),
        ]

    async def set_mode(self, mode: str) -> dict[str, object]:
        self._require_confirmation_setting()
        return await self.service.set_mode(mode)

    async def set_manual_override(self, enabled: bool) -> dict[str, object]:
        self._require_confirmation_setting()
        return await self.service.set_manual_override(enabled)

    async def set_climate_settings(self, profile: dict[str, object]) -> dict[str, object]:
        self._require_confirmation_setting()
        return await self.service.set_climate_settings(profile)

    def _require_confirmation_setting(self) -> None:
        if not self.settings.home_automation_require_confirmation:
            raise PermissionDenied(
                "State-changing greenhouse actions require confirmation and are disabled by configuration.",
                details={"setting": "home_automation_require_confirmation"},
            )
