"""Unlock feasibility research and evidence assessment.

Analyzes public technical documentation, firmware metadata, source
code, and documented device behavior. NEVER executes exploits,
bypasses secure boot, writes partitions, flashes firmware, or
unlocks bootloaders. SIM unlocking is never treated as bootloader
unlocking, OEM-setting availability is never treated as proof of
successful unlock, and root detection never proves bootloader
state. Feasibility labels are honest and evidence-backed; a device
is never labeled permanently unlockable/ununlockable without
adequate evidence.
"""

from __future__ import annotations

from mordecai.unlock_intel.capability_profiles import profile_for_codename
from mordecai.unlock_intel.models import (
    Confidence,
    DeviceProfile,
    EvidenceClassification,
    FeasibilityClassification,
    ResearchRecord,
    UnlockFeasibilityReport,
)


class UnlockResearcher:
    """Assesses unlock feasibility from a device profile + evidence."""

    def assess(
        self,
        device: DeviceProfile,
        evidence: list[ResearchRecord] | None = None,
    ) -> UnlockFeasibilityReport:
        evidence = evidence or []
        contradictions = self._detect_contradictions(device, evidence)
        classification, summary, risk, limitations = self._classify(
            device, evidence, contradictions
        )
        return UnlockFeasibilityReport(
            device=device,
            classification=classification,
            summary=summary,
            evidence=evidence,
            contradictions=contradictions,
            risk_assessment=risk,
            limitations=limitations,
        )

    # -- classification -------------------------------------------------

    def _classify(
        self,
        device: DeviceProfile,
        evidence: list[ResearchRecord],
        contradictions: list[str],
    ) -> tuple[FeasibilityClassification, str, str, list[str]]:
        codename = device.device_codename.value
        profile = profile_for_codename(codename)
        limitations: list[str] = []

        official = [r for r in evidence if r.evidence_classification in {
            EvidenceClassification.OFFICIAL_OEM_POLICY,
            EvidenceClassification.OFFICIAL_SOURCE,
        }]
        corroborated = [r for r in evidence if r.independent_corroboration]

        if profile is not None and profile.official_unlock_supported:
            summary = (
                f"Device family '{codename}' has a documented official "
                f"unlock path ({profile.official_unlock_notes or 'see profile'}). "
                "Exact model/regional eligibility still requires "
                "per-unit verification."
            )
            risk = (
                "Official unlocking typically wipes userdata and may "
                "trip hardware-backed warranty/Knox counters. Verify "
                "recovery path before proceeding."
            )
            limitations.append(
                "Profile data describes the device family, not this "
                "specific unit's eligibility."
            )
            return (
                FeasibilityClassification.OFFICIAL_UNLOCK_SUPPORTED
                if official or corroborated
                else FeasibilityClassification.DEVICE_SPECIFIC_INVESTIGATION_REQUIRED,
                summary,
                risk,
                limitations,
            )

        if official:
            summary = (
                "Official OEM policy evidence was found, but it does "
                "not confirm an unlock route for this exact model/"
                "variant. Eligibility remains unconfirmed."
            )
            risk = "Do not attempt unlock until exact-variant policy is confirmed."
            limitations.append("Official evidence found but not variant-specific.")
            return FeasibilityClassification.UNLOCK_ELIGIBILITY_UNKNOWN, summary, risk, limitations

        if evidence and corroborated:
            summary = (
                "Corroborated public research exists for this device, "
                "but no official unlock route is verified. Treat "
                "findings as research leads, not instructions."
            )
            risk = "Research findings may be outdated or variant-specific."
            limitations.append("No official unlock route verified.")
            return FeasibilityClassification.DOCUMENTED_RESEARCH_FINDING, summary, risk, limitations

        if evidence:
            summary = (
                "Single-source or uncorroborated evidence only. "
                "Independent corroboration is required before any "
                "feasibility claim."
            )
            risk = "Unverified sources may be wrong, outdated, or for a different variant."
            limitations.append("Evidence is not independently corroborated.")
            return FeasibilityClassification.DEVICE_SPECIFIC_INVESTIGATION_REQUIRED, summary, risk, limitations

        if contradictions:
            summary = (
                "Conflicting evidence was detected; feasibility "
                "cannot be assessed until contradictions are resolved."
            )
            risk = "Acting on contradictory evidence risks a bricked or locked device."
            limitations.append("Contradictions unresolved: " + "; ".join(contradictions))
            return FeasibilityClassification.DEVICE_SPECIFIC_INVESTIGATION_REQUIRED, summary, risk, limitations

        # No evidence at all.
        if device.model.value is None and codename is None:
            limitations.append("Device identity incomplete; cannot match research records.")
        summary = (
            "No verified unlock route found in available evidence. "
            "This is not proof the device can never be unlocked — "
            "device-specific investigation is required."
        )
        risk = "Unknown; do not attempt modification without research."
        limitations.append("Absence of evidence is not evidence of impossibility.")
        return FeasibilityClassification.NO_VERIFIED_UNLOCK_ROUTE, summary, risk, limitations

    # -- contradiction detection ----------------------------------------

    def _detect_contradictions(
        self,
        device: DeviceProfile,
        evidence: list[ResearchRecord],
    ) -> list[str]:
        contradictions: list[str] = []

        # Root present but bootloader reported locked: possible, but
        # flag it so nobody mistakes root for unlock state.
        if (
            device.root_status.value == "su_binary_present"
            and device.bootloader_state.value == "locked"
        ):
            contradictions.append(
                "Root binaries present while bootloader reports locked: "
                "root does not prove bootloader state."
            )

        # OEM setting on does not prove unlockability.
        if device.oem_unlock_setting.value == "1" and device.bootloader_state.value == "locked":
            contradictions.append(
                "OEM-unlock setting enabled while bootloader reports "
                "locked: the setting alone does not prove unlockability."
            )

        # Evidence records naming a different exact model than the device.
        device_model = device.model.value
        for record in evidence:
            if device_model and record.exact_model and device_model != record.exact_model:
                contradictions.append(
                    f"Evidence for '{record.exact_model}' does not match "
                    f"device model '{device_model}'."
                )

        # Evidence records naming a different codename.
        device_codename = device.device_codename.value
        for record in evidence:
            if (
                device_codename
                and record.product_codename
                and device_codename != record.product_codename
            ):
                contradictions.append(
                    f"Evidence for codename '{record.product_codename}' "
                    f"does not match device '{device_codename}'."
                )

        return contradictions


def assess_device(
    device: DeviceProfile,
    evidence: list[ResearchRecord] | None = None,
) -> UnlockFeasibilityReport:
    """Assess unlock feasibility for a device profile."""
    return UnlockResearcher().assess(device, evidence)
