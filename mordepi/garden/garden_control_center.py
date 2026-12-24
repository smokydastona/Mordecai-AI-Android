#!/usr/bin/env python3
"""Mordecai Garden Control Center service.

Reads greenhouse controller telemetry via the local HTTP API and exposes
a bounded JSON API for dashboards and the Mordecai plugin system.

This service does NOT modify actuator state. All control operations go
through the Mordecai greenhouse provider with operator confirmation.
"""

from __future__ import annotations

import json
import os
import signal
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

DEFAULT_PORT = 8080
DEFAULT_CONTROLLER_URL = "http://127.0.0.1:5000"
STATE_DIR = Path(os.environ.get("GARDEN_STATE_DIR", "/var/lib/mordecai/garden"))
LOG_DIR = Path(os.environ.get("GARDEN_LOG_DIR", "/var/log/mordecai"))


def load_env_file(path: Path) -> None:
    """Load KEY=VALUE environment defaults from a file if present."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


def get_controller_url() -> str:
    return os.environ.get(
        "GREENHOUSE_CONTROLLER_BASE_URL", DEFAULT_CONTROLLER_URL
    ).rstrip("/")


def fetch_json(url: str, timeout: float = 10.0) -> dict[str, Any]:
    """Fetch JSON from a URL, returning an empty dict on failure."""
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = resp.read()
            return json.loads(data.decode("utf-8", errors="replace"))
    except Exception:
        return {}


def normalize_state(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize greenhouse controller state into a stable dashboard model."""
    power_budget = raw.get("power_budget")
    if not isinstance(power_budget, dict):
        power_budget = {}

    uptime = raw.get("uptime")
    if isinstance(uptime, str) and uptime.isdigit():
        uptime = int(uptime)

    return {
        "mode": str(raw.get("mode", "UNKNOWN")),
        "safe_mode": bool(raw.get("safe_mode", False)),
        "reset_reason": raw.get("reset_reason"),
        "crop_profile": raw.get("crop_profile"),
        "crop_status": raw.get("crop_status"),
        "air_temperature": raw.get("air_temperature"),
        "humidity": raw.get("humidity"),
        "vpd": raw.get("vpd"),
        "dew_point": raw.get("dew_point"),
        "frost_risk": raw.get("frost_risk"),
        "battery_percent": raw.get("battery_percent"),
        "battery_voltage": raw.get("battery_voltage"),
        "health_score": raw.get("health_score"),
        "power_budget": power_budget,
        "manual_override": raw.get("manual_override"),
        "oled_idle_mode": raw.get("oled_idle_mode"),
        "oled_sleep": raw.get("oled_sleep"),
        "actuator_vent": raw.get("actuator_vent"),
        "actuator_fan": raw.get("actuator_fan"),
        "actuator_defogger": raw.get("actuator_defogger"),
        "actuator_grow_light": raw.get("actuator_grow_light"),
        "actuator_circulation": raw.get("actuator_circulation"),
        "connectivity": raw.get("connectivity"),
        "storage_status": raw.get("storage_status"),
        "last_remote_command": raw.get("last_remote_command"),
        "lora": raw.get("lora"),
        "uptime": uptime,
        "raw": raw,
    }


class ControlHandler(BaseHTTPRequestHandler):
    """HTTP handler for the garden control center read-only API."""

    controller_url: str = get_controller_url()

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        sys.stderr.write("%s - - [%s] %s\n" % (self.address_string(), self.log_date_time_string(), format % args))

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]

        if path == "/health":
            self._send_json(200, {"status": "ok", "service": "mordecai-garden"})
            return

        if path == "/api/garden/state":
            raw = fetch_json(f"{self.controller_url}/api/state")
            state = normalize_state(raw)
            state["controller_url"] = self.controller_url
            state["fetched_at"] = time.time()
            self._send_json(200, state)
            return

        if path == "/api/garden/summary":
            raw = fetch_json(f"{self.controller_url}/api/state")
            state = normalize_state(raw)
            summary = {
                "mode": state["mode"],
                "safe_mode": state["safe_mode"],
                "temperature": state["air_temperature"],
                "humidity": state["humidity"],
                "battery_percent": state["battery_percent"],
                "uptime_minutes": state["uptime"],
                "manual_override": state["manual_override"],
                "health_score": state["health_score"],
            }
            self._send_json(200, summary)
            return

        if path == "/api/garden/actuators":
            raw = fetch_json(f"{self.controller_url}/api/control")
            self._send_json(200, {"control": raw, "controller_url": self.controller_url})
            return

        if path == "/api/garden/climate":
            raw = fetch_json(f"{self.controller_url}/api/settings/climate")
            self._send_json(200, {"climate": raw, "controller_url": self.controller_url})
            return

        if path == "/api/garden/wifi":
            raw = fetch_json(f"{self.controller_url}/api/wifi/scan")
            self._send_json(200, {"wifi": raw, "controller_url": self.controller_url})
            return

        self._send_json(404, {"error": "not found"})


def main() -> int:
    load_env_file(Path("/etc/mordepi/garden/defaults.env"))
    load_env_file(Path("/etc/mordepi/garden/garden-config.yaml"))

    port = int(os.environ.get("GARDEN_PORT", str(DEFAULT_PORT)))
    ControlHandler.controller_url = get_controller_url()

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    server = ThreadingHTTPServer(("0.0.0.0", port), ControlHandler)

    def shutdown(signum, frame):  # noqa: ARG001
        server.shutdown()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    print(f"[mordecai-garden] listening on :{port}", flush=True)
    print(f"[mordecai-garden] controller: {ControlHandler.controller_url}", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
