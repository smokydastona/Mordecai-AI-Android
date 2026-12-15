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
    RootAccessInventory,
    RootAccessOption,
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
        exact_official = [
            record for record in official
            if record.independent_corroboration
            and device.model.is_known
            and record.exact_model.strip().casefold() == (device.model.value or "").strip().casefold()
            and record.product_codename
            and record.product_codename.strip().casefold() == (codename or "").strip().casefold()
            and (
                not record.regional_or_carrier_variant
                or record.regional_or_carrier_variant.strip().casefold()
                == (device.regional_variant.value or "").strip().casefold()
            )
        ]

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
                if exact_official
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


def inventory_root_access_options(
    device: DeviceProfile,
    evidence: list[ResearchRecord] | None = None,
) -> RootAccessInventory:
    """Inventory all supported research paths without performing mutations."""
    evidence = evidence or []
    codename = (device.device_codename.value or "").strip().lower()
    profile = profile_for_codename(codename)
    root_status = (device.root_status.value or "").lower()
    magisk_status = (device.magisk_status.value or "").lower()
    bootloader = (device.bootloader_state.value or "unknown").lower()
    oem_setting = (device.oem_unlock_setting.value or "unknown").lower()

    already_rooted = root_status in {"uid0_verified", "rooted"}
    options: list[RootAccessOption] = []

    if already_rooted:
        options.append(RootAccessOption(
            id="existing-root",
            title="Existing root access",
            category="active",
            status="available",
            description="Mordecai detected an existing privileged root surface.",
            risks=["Third-party root tooling may be unstable", "No hidden persistence is permitted"],
            confirmation_required=True,
            evidence_source="root_status",
        ))

    if magisk_status == "magisk_present":
        options.append(RootAccessOption(
            id="magisk-management",
            title="Magisk management",
            category="existing_tool",
            status="detected",
            description="Magisk is present. Mordecai may inspect status but not install or patch it.",
            risks=["Module conflicts", "Loss of banking/payment compatibility"],
            mutation_allowed=False,
        ))

    options.extend([
        RootAccessOption(
            id="shizuku-wireless-adb",
            title="Shizuku / wireless ADB",
            category="privileged_api",
            status="cataloged_user_authorized",
            description="Use Android's explicitly approved privileged-shell surface without permanent root.",
            requirements=["Shizuku app and operator approval", "ADB pairing only when the device exposes it"],
            risks=["ADB/Shizuku grants are revocable", "Not all operations are supported"],
            evidence_source="android_privilege_catalog",
        ),
        RootAccessOption(
            id="official-oem-unlock",
            title="Official OEM unlock workflow",
            category="bootloader",
            status="potential" if profile and profile.official_unlock_supported else "requires_verification",
            description="Search exact-model policy and prepare verified recovery checks. No unlock action is automated.",
            requirements=["Exact model and regional variant", "OEM unlock setting", "Verified recovery path", "Data backup"],
            risks=["User-data wipe", "Warranty and Knox counter effects", "Bootloader/partition damage"],
            evidence_source="official_or_public_evidence",
        ),
        RootAccessOption(
            id="vendor-recovery-fastboot",
            title="Vendor recovery / fastboot route",
            category="bootloader",
            status="cataloged",
            description="Document vendor recovery, Download Mode or fastboot checks and required PC/USB steps.",
            requirements=["Exact firmware and partition variant", "Compatible vendor tooling", "Recovery media"],
            risks=["Bricking", "Data wipe", "Anti-rollback and signature failures"],
            evidence_source="capability_profile",
        ),
        RootAccessOption(
            id="public-vulnerability-research",
            title="Public vulnerability research",
            category="research_only",
            status="cataloged_excluded",
            description="Track public security research for evidence only. Mordecai will not obtain or execute payloads.",
            requirements=["Independent corroboration", "Exact build applicability", "Verified recovery path"],
            risks=["Outdated or variant-mismatched exploit information", "Device instability"],
            mutation_allowed=False,
            evidence_source="public_research_catalog",
        ),
    ])

    if evidence:
        public = [record for record in evidence if record.evidence_classification in {
            EvidenceClassification.OFFICIAL_OEM_POLICY,
            EvidenceClassification.OFFICIAL_SOURCE,
            EvidenceClassification.PUBLIC_VULNERABILITY_RESEARCH,
        }]
        if public:
            options.append(RootAccessOption(
                id="evidence-matched-path",
                title="Evidence-matched research path",
                category="research",
                status="evidence_available",
                description="A cataloged record matches the supplied evidence set; exact-device applicability still requires confirmation.",
                risks=["Research may be obsolete", "Exact build and carrier variants may differ"],
                mutation_allowed=False,
                evidence_source="independent_research_record",
            ))

    return RootAccessInventory(
        device=device,
        options=options,
        already_rooted=already_rooted,
        no_root_required=True,
        confirmation_required=True,
        disclaimer=(
            "Inventory and research only. Mordecai does not download, stage, "
            f"execute or reconstruct exploit payloads. Bootloader={bootloader}; "
            f"OEM unlock={oem_setting}."
        ),
    )
