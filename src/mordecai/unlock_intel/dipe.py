from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from mordecai.unlock_intel.capability_profiles import profile_for_codename
from mordecai.unlock_intel.models import DeviceProfile
from mordecai.unlock_intel.root_engine import RootDiscoveryEngine
from mordecai.unlock_intel.vulnerability import AdvisoryRecord, VulnerabilityIntelligenceEngine


class DipeReport(BaseModel):
    contract: str = "mordecai-dipe/v1"
    device: DeviceProfile
    root_assessment: dict[str, Any]
    vulnerability_assessment: dict[str, Any]
    capability_profile: dict[str, Any] | None = None
    apk_analysis: dict[str, Any] | None = None
    mutation_performed: bool = False
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    disclaimer: str = (
        "Research and evidence report only. Applicability is not exploitability. "
        "No exploit, payload, firmware mutation or partition write is performed."
    )


class DeviceIntelligenceEngine:
    """Integrate device, root, vulnerability and reverse-engineering evidence."""

    def build(
        self,
        profile: DeviceProfile,
        advisories: list[AdvisoryRecord] | None = None,
        apk_analysis: dict[str, Any] | None = None,
    ) -> DipeReport:
        root = RootDiscoveryEngine().assess(profile)
        vulnerability = VulnerabilityIntelligenceEngine().assess(profile, advisories or [])
        codename = profile.device_codename.value if profile.device_codename.is_known else None
        capability = profile_for_codename(codename)
        return DipeReport(
            device=profile,
            root_assessment=root.model_dump(mode="json"),
            vulnerability_assessment=vulnerability.model_dump(mode="json"),
            capability_profile=capability.model_dump(mode="json") if capability else None,
            apk_analysis=apk_analysis,
        )
