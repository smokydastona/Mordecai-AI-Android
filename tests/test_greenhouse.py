import asyncio

from mordecai.config import Settings
from mordecai.greenhouse import GreenhouseControllerService
from providers.greenhouse import GreenhouseToolProvider


class FakeGreenhouseProxy:
    def __init__(self):
        self.calls = []
        self.state = {
            "mode": "AUTO",
            "safe_mode": False,
            "air_temperature": 27.5,
            "humidity": 68,
            "vpd": 1.1,
            "dew_point": 20.5,
            "frost_risk": False,
            "battery_percent": 83,
            "power_budget": {"servo_moves": True, "vent_fans": True},
            "manual_override": False,
            "uptime": "1234",
            "lora": {"acknowledged": 4, "rssi": -71},
        }

    async def request_json(self, method, url, headers=None):
        self.calls.append((method, url, None))
        if url.endswith("/api/state"):
            return self.state
        if url.endswith("/api/control"):
            return {"mode": "AUTO", "manual_override": False, "actuators": {}}
        if url.endswith("/api/settings/climate"):
            return {"profile_name": "tomato", "override_active": False}
        if url.endswith("/api/wifi/scan"):
            return {"access_points": ["garden-wifi"]}
        raise AssertionError(url)

    async def post_json(self, url, payload, headers=None):
        self.calls.append(("POST", url, payload))
        return {"accepted": True, "payload": payload}


def test_greenhouse_state_normalization_and_summary(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        greenhouse_controller_base_url="http://greenhouse.local",
    )
    proxy = FakeGreenhouseProxy()
    service = GreenhouseControllerService(settings, proxy)

    state = asyncio.run(service.get_state())
    assert state.mode == "AUTO"
    assert state.air_temperature == 27.5
    assert state.uptime == 1234
    assert state.power_budget["servo_moves"] is True
    assert state.lora["rssi"] == -71

    summary = asyncio.run(service.get_state_summary())
    assert summary["temperature"] == 27.5
    assert summary["health_score"] is None


def test_greenhouse_service_rejects_invalid_mode(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        greenhouse_controller_base_url="http://greenhouse.local",
    )
    service = GreenhouseControllerService(settings, FakeGreenhouseProxy())

    try:
        asyncio.run(service.set_mode("MANUAL"))
    except ValueError as exc:
        assert "AUTO" in str(exc)
    else:
        raise AssertionError("invalid mode was accepted")


def test_greenhouse_provider_requires_confirmation_for_mutations(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        greenhouse_controller_base_url="http://greenhouse.local",
        home_automation_require_confirmation=False,
    )
    provider = GreenhouseToolProvider(
        GreenhouseControllerService(settings, FakeGreenhouseProxy()), settings
    )
    tools = {manifest.tool: handler for manifest, handler in provider.tools()}

    assert tools["greenhouse.get_state"]

    try:
        asyncio.run(provider.set_mode("AUTO"))
    except Exception as exc:
        assert "confirmation" in str(exc).lower()
    else:
        raise AssertionError("mutation was allowed without confirmation")


def test_greenhouse_provider_manifest_risk_boundaries(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        greenhouse_controller_base_url="http://greenhouse.local",
    )
    provider = GreenhouseToolProvider(
        GreenhouseControllerService(settings, FakeGreenhouseProxy()), settings
    )
    manifests = {manifest.tool: manifest for manifest, _ in provider.tools()}

    assert manifests["greenhouse.get_state"].confirmation_policy == "never"
    assert manifests["greenhouse.set_mode"].confirmation_policy == "always"
    assert manifests["greenhouse.set_mode"].safe_mode_behavior == "deny"
