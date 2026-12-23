"""Capability-aware Mordecai model-family routing (Phase 7).

This router selects only configured model profiles that satisfy the requested
capabilities and device constraints. It never treats an installed model as
production accepted without an explicit acceptance status.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from mordecai_core.models.local_models import (
    AcceptanceStatus,
    LocalModelRegistry,
    ModelCapability,
    ModelFamily,
    ModelProfile,
)


@dataclass(frozen=True, slots=True)
class ModelRoutingRequest:
    task: str = "chat"
    required_capabilities: frozenset[ModelCapability] = frozenset({ModelCapability.CHAT})
    preferred_family: ModelFamily | str | None = None
    local_only: bool = False
    require_accepted: bool = False


@dataclass(frozen=True, slots=True)
class DeviceCapabilities:
    ram_mb: int = 0
    disk_free_mb: int = 0
    battery_percent: int | None = None
    thermal_status: str | None = None
    network_available: bool = True
    gpu_available: bool = False
    device_class: str | None = None


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    selected_profile: str | None
    selected_family: str | None
    reason: str
    candidates_considered: tuple[str, ...] = ()
    rejected: dict[str, str] = field(default_factory=dict)


class ModelFamilyRouter:
    """Select a model profile using explicit capability and hardware rules."""

    _accepted_statuses = frozenset({
        AcceptanceStatus.INFERENCE_TESTED,
        AcceptanceStatus.PRODUCTION_ACCEPTED,
    })

    def __init__(self, registry: LocalModelRegistry | None = None) -> None:
        self.registry = registry or LocalModelRegistry()

    def route(
        self,
        request: ModelRoutingRequest,
        device: DeviceCapabilities | None = None,
    ) -> RoutingDecision:
        device = device or DeviceCapabilities()
        profiles = [p for p in self.registry.load() if p.enabled]
        candidates = [p for p in profiles if p.modality == "chat"]
        rejected: dict[str, str] = {}
        considered: list[str] = []

        preferred = request.preferred_family
        preferred_value = preferred.value if isinstance(preferred, ModelFamily) else preferred

        ranked: list[tuple[int, ModelProfile]] = []
        for profile in candidates:
            name = profile.name.value if isinstance(profile.name, ModelFamily) else profile.name
            considered.append(name)
            if request.local_only and profile.runtime_fit == "cloud":
                rejected[name] = "local_only excludes cloud runtime"
                continue
            if profile.runtime_fit == "cloud" and not device.network_available:
                rejected[name] = "network unavailable"
                continue
            if request.require_accepted and profile.acceptance_status not in self._accepted_statuses:
                rejected[name] = f"acceptance status is {profile.acceptance_status.value}"
                continue
            capabilities = set(profile.capabilities)
            missing = request.required_capabilities - capabilities
            if missing:
                rejected[name] = f"missing capabilities: {sorted(c.value for c in missing)}"
                continue
            requirements = profile.hardware_requirements or {}
            min_ram = int(requirements.get("min_ram_mb", 0) or 0)
            min_disk = int(requirements.get("min_disk_mb", 0) or 0)
            if device.ram_mb and min_ram and device.ram_mb < min_ram:
                rejected[name] = f"requires {min_ram}MB RAM"
                continue
            if device.disk_free_mb and min_disk and device.disk_free_mb < min_disk:
                rejected[name] = f"requires {min_disk}MB free disk"
                continue
            if requirements.get("gpu") and not device.gpu_available:
                rejected[name] = "requires GPU"
                continue
            score = 0
            if preferred_value and (name == preferred_value or profile.family_id == preferred_value):
                score += 1000
            if profile.acceptance_status in self._accepted_statuses:
                score += 200
            if profile.runtime_fit == "phone" and device.device_class == "phone":
                score += 50
            if profile.runtime_fit == "mini_pc" and device.device_class == "mini_pc":
                score += 50
            if profile.runtime_fit != "cloud":
                score += 10
            score += len(capabilities & request.required_capabilities)
            ranked.append((score, profile))

        if not ranked:
            return RoutingDecision(
                selected_profile=None,
                selected_family=None,
                reason="No configured model satisfies the routing constraints.",
                candidates_considered=tuple(considered),
                rejected=rejected,
            )

        _, selected = max(ranked, key=lambda item: item[0])
        selected_name = selected.name.value if isinstance(selected.name, ModelFamily) else selected.name
        family = selected.family_id.value if isinstance(selected.family_id, ModelFamily) else selected.family_id
        return RoutingDecision(
            selected_profile=selected_name,
            selected_family=family,
            reason="Selected highest-ranked profile satisfying capabilities, acceptance, and device constraints.",
            candidates_considered=tuple(considered),
            rejected=rejected,
        )
