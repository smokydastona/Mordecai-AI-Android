"""Data models for the Unlock Intelligence subsystem.

Every field in a DeviceProfile carries a source and a confidence
level. Missing properties are reported as unknown (value=None),
never guessed. Research records carry full provenance so every
claim can be traced to its evidence.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field


class Confidence(str, Enum):
    """How much we trust a device-profile field value."""

    VERIFIED = "verified"        # Read directly from the device property
    REPORTED = "reported"        # Reported by a tool (e.g. fastboot getvar)
    INFERRED = "inferred"        # Derived from codename/fingerprint patterns
    UNKNOWN = "unknown"          # Not available / not checked


class DeviceField(BaseModel):
    """A single device-profile field with provenance.

    `value` is None when the property is unavailable; the field is
    then reported as unknown rather than guessed.
    """

    value: str | None = None
    source: str = "unknown"      # e.g. "getprop:ro.product.model", "fastboot:getvar:unlocked"
    confidence: Confidence = Confidence.UNKNOWN
    checked_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def is_known(self) -> bool:
        return self.value is not None and self.value != ""


class DeviceProfile(BaseModel):
    """Device fingerprint. Every field has source + confidence.

    Root status, bootloader state, and unlock capability are
    deliberately separate fields: root detection does NOT prove
    bootloader state, and neither proves unlockability.
    """

    manufacturer: DeviceField = Field(default_factory=DeviceField)
    brand: DeviceField = Field(default_factory=DeviceField)
    model: DeviceField = Field(default_factory=DeviceField)
    product: DeviceField = Field(default_factory=DeviceField)
    device_codename: DeviceField = Field(default_factory=DeviceField)
    hardware_platform: DeviceField = Field(default_factory=DeviceField)
    soc: DeviceField = Field(default_factory=DeviceField)
    architecture: DeviceField = Field(default_factory=DeviceField)
    hardware_revision: DeviceField = Field(default_factory=DeviceField)
    api_level: DeviceField = Field(default_factory=DeviceField)
    android_version: DeviceField = Field(default_factory=DeviceField)
    build_id: DeviceField = Field(default_factory=DeviceField)
    kernel_version: DeviceField = Field(default_factory=DeviceField)
    bootloader_version: DeviceField = Field(default_factory=DeviceField)
    usb_debugging: DeviceField = Field(default_factory=DeviceField)
    adb_authorization: DeviceField = Field(default_factory=DeviceField)
    selinux_status: DeviceField = Field(default_factory=DeviceField)
    encryption_state: DeviceField = Field(default_factory=DeviceField)
    ab_partitions: DeviceField = Field(default_factory=DeviceField)
    dynamic_partitions: DeviceField = Field(default_factory=DeviceField)
    recovery_available: DeviceField = Field(default_factory=DeviceField)
    regional_variant: DeviceField = Field(default_factory=DeviceField)
    available_storage: DeviceField = Field(default_factory=DeviceField)
    battery_condition: DeviceField = Field(default_factory=DeviceField)
    build_fingerprint: DeviceField = Field(default_factory=DeviceField)
    security_patch_level: DeviceField = Field(default_factory=DeviceField)
    bootloader_state: DeviceField = Field(default_factory=DeviceField)
    verified_boot_state: DeviceField = Field(default_factory=DeviceField)
    avb_info: DeviceField = Field(default_factory=DeviceField)
    oem_unlock_setting: DeviceField = Field(default_factory=DeviceField)
    fastboot_capabilities: DeviceField = Field(default_factory=DeviceField)
    root_status: DeviceField = Field(default_factory=DeviceField)
    magisk_status: DeviceField = Field(default_factory=DeviceField)
    partition_info: DeviceField = Field(default_factory=DeviceField)
    installed_components: DeviceField = Field(default_factory=DeviceField)
    kernel_config_available: DeviceField = Field(default_factory=DeviceField)
    collected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def summary(self) -> dict[str, str | None]:
        """Flat summary for display; unknown fields are None."""
        return {
            "manufacturer": self.manufacturer.value,
            "brand": self.brand.value,
            "model": self.model.value,
            "product": self.product.value,
            "device_codename": self.device_codename.value,
            "hardware_platform": self.hardware_platform.value,
            "soc": self.soc.value,
            "architecture": self.architecture.value,
            "hardware_revision": self.hardware_revision.value,
            "api_level": self.api_level.value,
            "android_version": self.android_version.value,
            "build_id": self.build_id.value,
            "kernel_version": self.kernel_version.value,
            "bootloader_version": self.bootloader_version.value,
            "usb_debugging": self.usb_debugging.value,
            "adb_authorization": self.adb_authorization.value,
            "selinux_status": self.selinux_status.value,
            "encryption_state": self.encryption_state.value,
            "ab_partitions": self.ab_partitions.value,
            "dynamic_partitions": self.dynamic_partitions.value,
            "recovery_available": self.recovery_available.value,
            "regional_variant": self.regional_variant.value,
            "available_storage": self.available_storage.value,
            "battery_condition": self.battery_condition.value,
            "build_fingerprint": self.build_fingerprint.value,
            "security_patch_level": self.security_patch_level.value,
            "bootloader_state": self.bootloader_state.value,
            "verified_boot_state": self.verified_boot_state.value,
            "avb_info": self.avb_info.value,
            "oem_unlock_setting": self.oem_unlock_setting.value,
            "fastboot_capabilities": self.fastboot_capabilities.value,
            "root_status": self.root_status.value,
            "magisk_status": self.magisk_status.value,
            "partition_info": self.partition_info.value,
            "installed_components": self.installed_components.value,
            "kernel_config_available": self.kernel_config_available.value,
        }


class EvidenceClassification(str, Enum):
    OFFICIAL_OEM_POLICY = "official_oem_policy"
    OFFICIAL_SOURCE = "official_source"
    DEVICE_TREE = "device_tree"
    FIRMWARE_METADATA = "firmware_metadata"
    PUBLIC_VULNERABILITY_RESEARCH = "public_vulnerability_research"
    COMMUNITY_REPORT = "community_report"
    PRESS_RELEASE = "press_release"
    UNKNOWN_SOURCE = "unknown_source"


class ResearchRecord(BaseModel):
    """One piece of unlock-related evidence with full provenance."""

    manufacturer: str
    exact_model: str
    product_codename: str | None = None
    regional_or_carrier_variant: str | None = None
    firmware_build_applicability: str | None = None
    source_url: str
    source_publication_date: str | None = None
    retrieval_date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    evidence_excerpt: str
    evidence_classification: EvidenceClassification = EvidenceClassification.UNKNOWN_SOURCE
    confidence: Confidence = Confidence.UNKNOWN
    independent_corroboration: bool = False
    known_limitations: list[str] = Field(default_factory=list)


class FeasibilityClassification(str, Enum):
    """Honest feasibility labels. Never 'permanently unlockable'."""

    OFFICIAL_UNLOCK_SUPPORTED = "official_unlock_supported"
    OFFICIAL_UNLOCK_RESTRICTED = "official_unlock_restricted"
    UNLOCK_ELIGIBILITY_UNKNOWN = "unlock_eligibility_unknown"
    DOCUMENTED_RESEARCH_FINDING = "documented_research_finding"
    NO_VERIFIED_UNLOCK_ROUTE = "no_verified_unlock_route_found"
    DEVICE_SPECIFIC_INVESTIGATION_REQUIRED = "device_specific_investigation_required"


class UnlockFeasibilityReport(BaseModel):
    """Aggregate feasibility assessment for one exact device."""

    device: DeviceProfile
    classification: FeasibilityClassification
    summary: str
    evidence: list[ResearchRecord] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    risk_assessment: str = ""
    limitations: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    disclaimer: str = (
        "Research only. This report does not unlock, flash, or modify "
        "any device. Destructive operations require explicit operator "
        "confirmation and a verified recovery path."
    )


class RootAccessOption(BaseModel):
    """One cataloged route to privilege or root-level device access."""

    id: str
    title: str
    category: str
    status: str
    description: str
    risks: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    confirmation_required: bool = True
    mutation_allowed: bool = False
    evidence_source: str = "local_device_profile"


class RootAccessInventory(BaseModel):
    """Complete cataloged, non-destructive root-access inventory."""

    device: DeviceProfile
    options: list[RootAccessOption] = Field(default_factory=list)
    already_rooted: bool = False
    no_root_required: bool = True
    confirmation_required: bool = True
    disclaimer: str = (
        "Inventory and research only. Mordecai does not download, stage, "
        "execute or reconstruct exploit payloads. Any privileged or "
        "destructive action requires a separate explicit user confirmation."
    )
