from __future__ import annotations

from mordecai_core.model_routing import DeviceCapabilities, ModelFamilyRouter, ModelRoutingRequest
from mordecai_core.models.local_models import AcceptanceStatus, ModelCapability, ModelFamily, ModelProfile


class Registry:
    def __init__(self, profiles):
        self._profiles = profiles

    def load(self):
        return list(self._profiles)


def profiles():
    return [
        ModelProfile(
            name=ModelFamily.LUMINA,
            provider="llama.cpp",
            modality="chat",
            command="llama-cli",
            context_window=8192,
            family_id=ModelFamily.LUMINA,
            capabilities=(ModelCapability.CHAT, ModelCapability.TOOL_USE),
            runtime_fit="phone",
            acceptance_status=AcceptanceStatus.CONFIGURED,
            hardware_requirements={"min_ram_mb": 1024, "min_disk_mb": 1000, "gpu": False},
        ),
        ModelProfile(
            name=ModelFamily.CAELUM,
            provider="llama.cpp",
            modality="chat",
            command="llama-cli",
            context_window=32768,
            family_id=ModelFamily.CAELUM,
            capabilities=(ModelCapability.CHAT, ModelCapability.CODING, ModelCapability.TOOL_USE),
            runtime_fit="mini_pc",
            acceptance_status=AcceptanceStatus.INFERENCE_TESTED,
            hardware_requirements={"min_ram_mb": 8192, "min_disk_mb": 1000, "gpu": True},
        ),
        ModelProfile(
            name=ModelFamily.NEURALIS,
            provider="openai-compatible",
            modality="chat",
            command="python",
            context_window=32768,
            family_id=ModelFamily.NEURALIS,
            capabilities=(ModelCapability.CHAT, ModelCapability.CODING),
            runtime_fit="cloud",
            acceptance_status=AcceptanceStatus.CONFIGURED,
        ),
    ]


def test_local_phone_routes_to_lumina_for_chat():
    decision = ModelFamilyRouter(Registry(profiles())).route(
        ModelRoutingRequest(local_only=True),
        DeviceCapabilities(ram_mb=2048, disk_free_mb=4096, device_class="phone"),
    )
    assert decision.selected_profile == ModelFamily.LUMINA.value
    assert "mordecai-neuralis" in decision.rejected


def test_coding_routes_to_accepted_caelum_on_gpu_host():
    decision = ModelFamilyRouter(Registry(profiles())).route(
        ModelRoutingRequest(required_capabilities=frozenset({ModelCapability.CODING}), require_accepted=True),
        DeviceCapabilities(ram_mb=16384, disk_free_mb=4096, gpu_available=True, device_class="mini_pc"),
    )
    assert decision.selected_profile == ModelFamily.CAELUM.value


def test_unsupported_constraints_fail_closed():
    decision = ModelFamilyRouter(Registry(profiles())).route(
        ModelRoutingRequest(required_capabilities=frozenset({ModelCapability.VISION})),
        DeviceCapabilities(ram_mb=16384, disk_free_mb=4096, gpu_available=True),
    )
    assert decision.selected_profile is None
    assert decision.rejected
