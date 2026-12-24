from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from mordecai.config import Settings
from mordecai.proxy import SafeHttpClient
from mordecai_core.tool_registry import ProviderUnavailable, ToolManifest


def _join_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


@dataclass(frozen=True, slots=True)
class GreenhouseState:
    """Structured greenhouse controller state snapshot."""

    mode: str
    safe_mode: bool
    reset_reason: str | None
    crop_profile: str | None
    crop_status: str | None
    air_temperature: float | None
    humidity: float | None
    vpd: float | None
    dew_point: float | None
    frost_risk: bool | None
    battery_percent: float | None
    battery_voltage: float | None
    health_score: float | None
    power_budget: dict[str, bool] | None
    manual_override: bool | None
    oled_idle_mode: str | None
    oled_sleep: bool | None
    actuator_vent: bool | None
    actuator_fan: bool | None
    actuator_defogger: bool | None
    actuator_grow_light: bool | None
    actuator_circulation: bool | None
    connectivity: dict[str, Any] | None
    storage_status: dict[str, Any] | None
    last_remote_command: dict[str, Any] | None
    lora: dict[str, Any] | None
    uptime: int | None
    raw_json: dict[str, Any]


class GreenhouseControllerService:
    """Integration service for the Mini Greenhouse Controller
    (Solar-LORA-Greenhouse-Automation).

    Connects to the controller's local HTTP API surface documented at
    https://github.com/smokydastona/Solar-LORA-Greenhouse-Automation/blob/main/docs/api.md
    """

    backend_name = "greenhouse-controller"

    def __init__(self, settings: Settings, proxy: SafeHttpClient) -> None:
        self.settings = settings
        self.proxy = proxy
        self.base_url = settings.greenhouse_controller_base_url or ""
        self.allowed_device_ids = frozenset(settings.greenhouse_allowed_device_ids)

    def is_configured(self) -> bool:
        return bool(self.base_url)

    def allows_device(self, device_id: str) -> bool:
        if not self.allowed_device_ids:
            return True
        return device_id in self.allowed_device_ids

    async def get_state(self) -> GreenhouseState:
        """Read the full controller state snapshot via GET /api/state."""
        if not self.base_url:
            raise ProviderUnavailable("Greenhouse controller base URL not configured.")
        url = _join_url(self.base_url, "/api/state")
        payload: dict[str, Any] = await self.proxy.request_json("GET", url)
        return self._normalize_state(payload)

    def _normalize_state(self, raw: dict[str, Any]) -> GreenhouseState:
        power_budget = raw.get("power_budget")
        if not isinstance(power_budget, dict):
            power_budget = None
        else:
            power_budget = {
                "servo_moves": bool(power_budget.get("servo_moves")),
                "vent_fans": bool(power_budget.get("vent_fans")),
                "defogger": bool(power_budget.get("defogger")),
                "grow_light": bool(power_budget.get("grow_light")),
                "circulation": bool(power_budget.get("circulation")),
            }

        uptime = raw.get("uptime")
        if isinstance(uptime, str) and uptime.isdigit():
            uptime = int(uptime)
        elif isinstance(uptime, (int, float)):
            uptime = int(uptime)
        else:
            uptime = None

        return GreenhouseState(
            mode=str(raw.get("mode", "UNKNOWN")),
            safe_mode=bool(raw.get("safe_mode", False)),
            reset_reason=str(raw.get("reset_reason")) if raw.get("reset_reason") else None,
            crop_profile=str(raw.get("crop_profile")) if raw.get("crop_profile") else None,
            crop_status=str(raw.get("crop_status")) if raw.get("crop_status") else None,
            air_temperature=raw.get("air_temperature"),
            humidity=raw.get("humidity"),
            vpd=raw.get("vpd"),
            dew_point=raw.get("dew_point"),
            frost_risk=bool(raw.get("frost_risk")) if raw.get("frost_risk") is not None else None,
            battery_percent=raw.get("battery_percent"),
            battery_voltage=raw.get("battery_voltage"),
            health_score=raw.get("health_score"),
            power_budget=power_budget,
            manual_override=bool(raw.get("manual_override")) if raw.get("manual_override") is not None else None,
            oled_idle_mode=str(raw.get("oled_idle_mode")) if raw.get("oled_idle_mode") else None,
            oled_sleep=bool(raw.get("oled_sleep")) if raw.get("oled_sleep") is not None else None,
            actuator_vent=bool(raw.get("actuator_vent")) if raw.get("actuator_vent") is not None else None,
            actuator_fan=bool(raw.get("actuator_fan")) if raw.get("actuator_fan") is not None else None,
            actuator_defogger=bool(raw.get("actuator_defogger")) if raw.get("actuator_defogger") is not None else None,
            actuator_grow_light=bool(raw.get("actuator_grow_light")) if raw.get("actuator_grow_light") is not None else None,
            actuator_circulation=bool(raw.get("actuator_circulation")) if raw.get("actuator_circulation") is not None else None,
            connectivity=raw.get("connectivity"),
            storage_status=raw.get("storage_status") if isinstance(raw.get("storage_status"), dict) else None,
            last_remote_command=raw.get("last_remote_command"),
            lora=raw.get("lora"),
            uptime=uptime,
            raw_json=raw,
        )

    def to_summary(self, state: GreenhouseState) -> dict[str, Any]:
        return {
            "mode": state.mode,
            "safe_mode": state.safe_mode,
            "temperature": state.air_temperature,
            "humidity": state.humidity,
            "battery_percent": state.battery_percent,
            "uptime_minutes": state.uptime,
            "power_budget": state.power_budget,
            "manual_override": state.manual_override,
            "health_score": state.health_score,
        }

    async def get_state_summary(self) -> dict[str, Any]:
        state = await self.get_state()
        return self.to_summary(state)

    async def set_mode(self, mode: str) -> dict[str, Any]:
        """Send a mode command via POST /api/control/mode.

        Supported modes: ``AUTO``, ``OPEN``, ``CLOSED``.
        """
        if mode not in ("AUTO", "OPEN", "CLOSED"):
            raise ValueError(f"Invalid mode '{mode}'. Supported: AUTO, OPEN, CLOSED.")
        url = _join_url(self.base_url, "/api/control/mode")
        return await self.proxy.post_json(url, {"mode": mode})

    async def get_actuators(self) -> dict[str, Any]:
        url = _join_url(self.base_url, "/api/control")
        return await self.proxy.request_json("GET", url)

    async def get_manual_override(self) -> dict[str, Any]:
        url = _join_url(self.base_url, "/api/control")
        return await self.proxy.request_json("GET", url)

    async def set_manual_override(self, enabled: bool) -> dict[str, Any]:
        url = _join_url(self.base_url, "/api/control/manual")
        return await self.proxy.post_json(url, {"enabled": enabled})

    async def get_climate_settings(self) -> dict[str, Any]:
        url = _join_url(self.base_url, "/api/settings/climate")
        return await self.proxy.request_json("GET", url)

    async def set_climate_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = _join_url(self.base_url, "/api/settings/climate")
        return await self.proxy.post_json(url, payload)

    async def get_wifi_scan(self) -> dict[str, Any]:
        url = _join_url(self.base_url, "/api/wifi/scan")
        return await self.proxy.request_json("GET", url)

    async def reset_climate(self) -> dict[str, Any]:
        url = _join_url(self.base_url, "/api/settings/climate/reset")
        return await self.proxy.post_json(url, {})
