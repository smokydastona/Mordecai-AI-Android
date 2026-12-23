from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from mordecai.unlock_intel.capability_profiles import profile_for_codename
from mordecai.unlock_intel.models import DeviceProfile
from mordecai.unlock_intel.pydantic_compat import to_json_dict
from mordecai.unlock_intel.root_engine import RootDiscoveryEngine
from mordecai.unlock_intel.vulnerability import AdvisoryRecord, VulnerabilityIntelligenceEngine


class DipeReport(BaseModel):
    contract: str = "mordecai-dipe/v1"
    device: DeviceProfile
    root_assessment: dict[str, Any]
    vulnerability_assessment: dict[str, Any]
    capability_profile: dict[str, Any] | None = None
    apk_analysis: dict[str, Any] | None = None
    engineering_plan: list[str] = Field(default_factory=list)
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
        plan = [
            f"Collect or verify device evidence: {question}"
            for question in vulnerability.unresolved_questions
        ]
        if not advisories:
            plan.append("Supply sourced advisory records or explicitly opt in to an NVD CVE lookup; assess applicability separately.")
        plan.extend(f"Investigate root compatibility: {question}" for question in root.unresolved_questions)
        if apk_analysis is None:
            plan.append("Optionally inspect an authorized, workspace-confined decoded APK; static findings do not establish runtime behavior.")
        plan.append("Verify exact-device recovery and backups before separately authorized consequential actions.")
        return DipeReport(
            device=profile,
            root_assessment=to_json_dict(root),
            vulnerability_assessment=to_json_dict(vulnerability),
            capability_profile=to_json_dict(capability) if capability else None,
            apk_analysis=apk_analysis,
            engineering_plan=plan,
        )
