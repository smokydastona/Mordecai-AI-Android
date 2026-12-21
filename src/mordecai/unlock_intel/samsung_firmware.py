from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field

from mordecai.unlock_intel.pydantic_compat import to_json_dict


class FirmwareEvidenceStatus(str, Enum):
    VERIFIED = "verified"
    REPORTED = "reported"
    UNKNOWN = "unknown"


class PrivilegedSurfaceReference(BaseModel):
    repository: str
    license_status: str
    platform: str
    uid_mode: str | None = None
    read_only_diagnostics: list[str] = Field(default_factory=list)
    excluded_operations: list[str] = Field(default_factory=list)


PRIVILEGED_SURFACE_REFERENCES: tuple[PrivilegedSurfaceReference, ...] = (
    PrivilegedSurfaceReference(
        repository="bjendaik/DexAdvanced",
        license_status="No repository license file found in the referenced checkout",
        platform="Samsung DeX",
        uid_mode="uid=2000 (ADB shell/Shizuku); uid=0 rejected",
        read_only_diagnostics=[
            "Shizuku availability",
            "UID 2000 vs UID 0 mode",
            "display and DeX capability detection",
            "battery protection setting and rollback status",
        ],
        excluded_operations=[
            "display mode mutation",
            "phone-screen control",
            "input injection",
            "S Pen/USB/charge mutation",
            "arbitrary UID 0 shell",
        ],
    ),
    PrivilegedSurfaceReference(
        repository="combeng6th/DirtyInit",
        license_status="No repository license file found",
        platform="Samsung Android init namespace",
        uid_mode="exploit-derived init namespace; not a supported Mordecai privilege",
        read_only_diagnostics=[
            "exploit provenance",
            "root-status separation",
            "bootloader/Verified Boot evidence",
        ],
        excluded_operations=[
            "DirtyFrag/DirtyInit payload",
            "init socket/CLI",
            "libbase.so/LogMessage overwrite",
            "OverlayFS persistence",
            "SELinux transition or permissive-mode setup",
        ],
    ),
    PrivilegedSurfaceReference(
        repository="GanishaMGN/a50s-root",
        license_status="MIT for repository scripts/docs; third-party binaries separately licensed",
        platform="Samsung Galaxy A50s SM-A507FN",
        uid_mode="reported uid=0 root only after external boot/image workflows",
        read_only_diagnostics=[
            "exact-model/build provenance",
            "kernel and SW revision reporting",
            "backup and Knox/recovery warnings",
        ],
        excluded_operations=[
            "bootloader unlock",
            "Odin firmware/boot/recovery flashing",
            "initramfs patching or boot image writes",
            "TWRP/GSI/ROM ZIP flashing",
        ],
    ),
)


def privileged_surface_reference_for(repository: str | None = None) -> PrivilegedSurfaceReference | None:
    normalized = (repository or "").strip().lower()
    if not normalized:
        return None
    for reference in PRIVILEGED_SURFACE_REFERENCES:
        if reference.repository.lower() == normalized:
            return reference
    return None


class SamsungFirmwareReference(BaseModel):
    model: str
    codename: str | None = None
    incremental_build: str
    android_version: str | None = None
    one_ui: str | None = None
    security_patch: str | None = None
    kernel_release: str | None = None
    bootloader_locked: bool | None = None
    knox_status: str | None = None
    verified_boot: str | None = None
    source: str
    status: FirmwareEvidenceStatus = FirmwareEvidenceStatus.REPORTED
    known_limitations: list[str] = Field(default_factory=list)


SAMSUNG_FIRMWARE_REFERENCES: tuple[SamsungFirmwareReference, ...] = (
    SamsungFirmwareReference(
        model="SM-X520",
        codename="gts10fewifi",
        incremental_build="X520XXSBCZI2",
        android_version="16",
        one_ui="8",
        kernel_release="6.6.102-android15-8-abX520XXSBCZI2-4k",
        bootloader_locked=True,
        knox_status="0",
        verified_boot="green",
        source="https://github.com/CarlenGoss/Galaxy-Tab-S10-FE-root-temporal",
        status=FirmwareEvidenceStatus.REPORTED,
        known_limitations=[
            "Exact-build hardware evidence is public repository documentation, not OEM publication.",
            "Do not infer support for another build or variant from this record.",
        ],
    ),
    SamsungFirmwareReference(
        model="SM-A507FN",
        codename="a50s",
        incremental_build="A507FNXXS7DWD1",
        android_version="11",
        security_patch="unknown",
        kernel_release="4.14.113-24260844",
        bootloader_locked=None,
        knox_status="unknown",
        verified_boot="unknown",
        source="https://github.com/GanishaMGN/a50s-root",
        status=FirmwareEvidenceStatus.REPORTED,
        known_limitations=[
            "Exact-build evidence comes from repository documentation, not Samsung OEM publication.",
            "The repository documents bootloader unlock, Odin flashing, recovery Magisk and initramfs root workflows; Mordecai does not execute or stage them.",
            "A matching build does not imply support for another SW revision or regional variant.",
        ],
    ),
    SamsungFirmwareReference(
        model="SM-G990B",
        codename="r9q",
        incremental_build="G990BXXSLIZH2",
        android_version="16",
        one_ui="8",
        kernel_release="5.4.289-qgki-32192773-abG990BXXSLIZH2",
        bootloader_locked=True,
        verified_boot="unknown",
        source="https://github.com/k-o-n-t-o-r/ghostlock-sm-g990b",
        status=FirmwareEvidenceStatus.REPORTED,
        known_limitations=[
            "Exact-build hardware evidence is repository documentation.",
            "The record does not authorize exploit execution and provides no payload integration.",
        ],
    ),
)


def normalize_incremental_build(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper()).strip()


def firmware_reference_for(model: str | None = None, incremental_build: str | None = None) -> SamsungFirmwareReference | None:
    normalized_model = (model or "").strip().upper()
    normalized_build = normalize_incremental_build(incremental_build or "")
    for reference in SAMSUNG_FIRMWARE_REFERENCES:
        if normalized_model and normalized_model != reference.model:
            continue
        if normalized_build and normalized_build != reference.incremental_build:
            continue
        if normalized_model and not normalized_build:
            return reference
        if normalized_build and not normalized_model:
            return reference
        if normalized_model == reference.model and normalized_build == reference.incremental_build:
            return reference
    return None


def parse_samsung_fingerprint(model: str | None = None, fingerprint: str | None = None,
                              incremental_build: str | None = None) -> dict:
    inferred_build = incremental_build
    if fingerprint:
        match = re.search(r"/([^/:]+):", fingerprint)
        if match:
            candidate = match.group(1)
            if re.fullmatch(r"[A-Z0-9]+", candidate):
                inferred_build = inferred_build or candidate
    normalized_model = (model or "").strip().upper() or None
    normalized_build = normalize_incremental_build(inferred_build or "") or None
    reference = firmware_reference_for(normalized_model, normalized_build)
    privileged = privileged_surface_reference_for(
        "GanishaMGN/a50s-root" if normalized_model == "SM-A507FN" else
        "bjendaik/DexAdvanced" if normalized_model in {"SM-S928B", "SM-S928U", "SM-S928N"} else None
    )
    if fingerprint and normalized_model:
        if not privileged:
            privileged = privileged_surface_reference_for("combeng6th/DirtyInit") if "dirtyfrag" in fingerprint.lower() else None
    return {
        "model": normalized_model,
        "incremental_build": normalized_build,
        "reference": to_json_dict(reference) if reference else None,
        "privileged_surface_reference": to_json_dict(privileged) if privileged else None,
        "status": "matched_exact_build" if reference else "unknown_or_not_cataloged",
        "exploit_payload_integration": False,
        "modifying_operation_allowed": False,
    }
