"""Device capability profiles.

Replaces hardcoded single-device assumptions (the Galaxy S10e
reference device) with declarative, per-device capability data.
Profiles describe what a device family *may* support; they are not
proof that a specific unit can unlock — that requires the research
pipeline in `research.py` plus on-device verification.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class DeviceCapabilityProfile(BaseModel):
    """Declarative capabilities for one device family/codename."""

    codename: str
    manufacturer: str
    models: list[str] = Field(default_factory=list)
    soc: str | None = None
    official_unlock_supported: bool | None = None
    official_unlock_notes: str | None = None
    recovery_path: str | None = None
    known_partitions: list[str] = Field(default_factory=list)
    system_as_root: bool | None = None
    notes: str | None = None


# Reference-device profile (Galaxy S10e / beyond0lte). Kept as data,
# not as hardcoded behavior in universal code paths.
GALAXY_S10E_PROFILE = DeviceCapabilityProfile(
    codename="beyond0lte",
    manufacturer="Samsung",
    models=["SM-G970F", "SM-G970F/DS", "SM-G970N"],
    soc="Exynos 9820",
    official_unlock_supported=True,
    official_unlock_notes=(
        "Samsung allows bootloader unlocking on Exynos models via the "
        "OEM Unlock setting, but Knox will trip (0x1) on unlock, "
        "permanently disabling Knox-dependent features. Variant and "
        "regional eligibility must be verified per unit."
    ),
    recovery_path="Download Mode (volume-down + power) with Odin/Heimdall",
    known_partitions=["boot", "recovery", "vbmeta", "system", "vendor", "product"],
    system_as_root=True,
    notes=(
        "Reference device for Mode B exploration only. Snapdragon "
        "variants and other regions may have locked-down bootloaders. "
        "Never assume S10e behavior for other devices."
    ),
)

GALAXY_TAB_S10_FE_PROFILE = DeviceCapabilityProfile(
    codename="gts10fewifi",
    manufacturer="Samsung",
    models=["SM-X520"],
    soc="Exynos 1580",
    official_unlock_supported=None,
    recovery_path="Stock recovery/Download Mode; no bootloader mutation performed by Mordecai",
    known_partitions=["boot", "init_boot", "vendor_boot", "vbmeta", "super"],
    system_as_root=True,
    notes="Exact-build reference only. Bootloader and exploit state require on-device verification.",
)

GALAXY_S21_FE_PROFILE = DeviceCapabilityProfile(
    codename="r9q",
    manufacturer="Samsung",
    models=["SM-G990B"],
    soc="Qualcomm Snapdragon 888",
    official_unlock_supported=None,
    recovery_path="Stock recovery/Download Mode; no bootloader mutation performed by Mordecai",
    known_partitions=["boot", "init_boot", "vendor_boot", "vbmeta", "super"],
    system_as_root=True,
    notes="Exact-build reference only. Root exploit state is transient and must not be inferred from model/codename.",
)

CAPABILITY_PROFILES: dict[str, DeviceCapabilityProfile] = {
    GALAXY_S10E_PROFILE.codename: GALAXY_S10E_PROFILE,
    GALAXY_TAB_S10_FE_PROFILE.codename: GALAXY_TAB_S10_FE_PROFILE,
    GALAXY_S21_FE_PROFILE.codename: GALAXY_S21_FE_PROFILE,
}


def profile_for_codename(codename: str | None) -> DeviceCapabilityProfile | None:
    """Return the capability profile for a codename, or None."""
    if not codename:
        return None
    return CAPABILITY_PROFILES.get(codename.strip().lower())
