from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from typing import Iterable


class ProviderKeyPool:
    """Ordered, in-memory rotating provider key pool; values never appear in snapshots."""

    def __init__(
        self,
        provider_keys: dict[str, Iterable[str]] | None = None,
        *,
        failed_cooldown_seconds: float = 300.0,
    ) -> None:
        self._lock = threading.RLock()
        self._keys: dict[str, list[str]] = {}
        self._positions: dict[str, int] = {}
        self._failed_until: dict[tuple[str, str], datetime] = {}
        self.failed_cooldown_seconds = failed_cooldown_seconds
        for provider, keys in (provider_keys or {}).items():
            cleaned = list(dict.fromkeys(str(key).strip() for key in keys if str(key).strip()))
            if cleaned:
                self._keys[provider.strip().lower()] = cleaned
                self._positions[provider.strip().lower()] = 0

    def next_key(self, provider: str) -> str | None:
        provider = provider.strip().lower()
        with self._lock:
            keys = self._keys.get(provider)
            if not keys:
                return None
            now = datetime.now(UTC)
            usable = [
                key for key in keys
                if self._failed_until.get((provider, key), now) <= now
            ]
            if not usable:
                return None
            position = self._positions.get(provider, 0) % len(keys)
            for offset in range(len(keys)):
                candidate = keys[(position + offset) % len(keys)]
                if candidate in usable:
                    self._positions[provider] = (position + offset + 1) % len(keys)
                    return candidate
            return None

    def mark_failed(self, provider: str, key: str) -> None:
        provider = provider.strip().lower()
        with self._lock:
            self._failed_until[(provider, key)] = datetime.now(UTC) + timedelta(seconds=self.failed_cooldown_seconds)

    def snapshot(self) -> dict[str, dict[str, int]]:
        with self._lock:
            now = datetime.now(UTC)
            result: dict[str, dict[str, int]] = {}
            for provider, keys in sorted(self._keys.items()):
                active = sum(1 for key in keys if self._failed_until.get((provider, key), now) <= now)
                result[provider] = {"key_count": len(keys), "active_count": active, "position": self._positions.get(provider, 0)}
            return result
