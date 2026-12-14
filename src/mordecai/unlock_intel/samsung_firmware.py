from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field


class FirmwareEvidenceStatus(str, Enum):
    VERIFIED = "verified"
    REPORTED = "reported"
    UNKNOWN = "unknown"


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
    return {
        "model": normalized_model,
        "incremental_build": normalized_build,
        "reference": reference.model_dump(mode="json") if reference else None,
        "status": "matched_exact_build" if reference else "unknown_or_not_cataloged",
        "exploit_payload_integration": False,
        "modifying_operation_allowed": False,
    }
