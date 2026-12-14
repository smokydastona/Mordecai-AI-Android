from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from typing import Any


class ResourceLeaseManager:
    """Non-overlapping named resource leases for terminal/browser/APK/debugger resources."""

    def __init__(self, timeout_seconds: float = 600.0):
        self.timeout_seconds = timeout_seconds
        self._lock = threading.RLock()
        self._leases: dict[str, dict[str, Any]] = {}

    def acquire(self, resource_id: str, run_id: str, process_id: int) -> dict[str, Any]:
        now = datetime.now(UTC)
        with self._lock:
            current = self._leases.get(resource_id)
            if current:
                expires = current["expires_at"]
                if now < expires:
                    return {"acquired": False, "owner": {"runId": current["run_id"], "processId": current["process_id"]}}
            lease = {
                "run_id": run_id,
                "process_id": process_id,
                "acquired_at": now,
                "expires_at": now + timedelta(seconds=self.timeout_seconds),
            }
            self._leases[resource_id] = lease
            return {"acquired": True, "owner": {"runId": run_id, "processId": process_id}, "expires_at": lease["expires_at"]}

    def heartbeat(self, resource_id: str, run_id: str) -> bool:
        with self._lock:
            current = self._leases.get(resource_id)
            if not current or current["run_id"] != run_id:
                return False
            current["expires_at"] = datetime.now(UTC) + timedelta(seconds=self.timeout_seconds)
            return True

    def release(self, resource_id: str, run_id: str) -> bool:
        with self._lock:
            current = self._leases.get(resource_id)
            if not current or current["run_id"] != run_id:
                return False
            del self._leases[resource_id]
            return True

    def snapshot(self) -> list[dict[str, Any]]:
        now = datetime.now(UTC)
        with self._lock:
            active: list[dict[str, Any]] = []
            stale = []
            for resource_id, lease in self._leases.items():
                if now >= lease["expires_at"]:
                    stale.append(resource_id)
                    continue
                active.append({"resource_id": resource_id, "runId": lease["run_id"], "processId": lease["process_id"], "expires_at": lease["expires_at"].isoformat()})
            for resource_id in stale:
                del self._leases[resource_id]
            return active
