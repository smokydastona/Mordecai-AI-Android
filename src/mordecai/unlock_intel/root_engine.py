from __future__ import annotations

from datetime import UTC, datetime, timedelta
import hashlib
import json
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from mordecai.unlock_intel.models import DeviceProfile, RootAccessOption
from mordecai.unlock_intel.root_operations import RootOperationContract
from mordecai.unlock_intel.vulnerability import VulnerabilityIntelligenceEngine


class DiscoveryStatus(str, Enum):
    VERIFIED_COMPATIBLE = "VERIFIED_COMPATIBLE"
    LIKELY_COMPATIBLE = "LIKELY_COMPATIBLE"
    POSSIBLE_UNVERIFIED = "POSSIBLE_UNVERIFIED"
    INCOMPATIBLE = "INCOMPATIBLE"
    UNAVAILABLE = "UNAVAILABLE"
    BLOCKED_BY_DEVICE = "BLOCKED_BY_DEVICE"
    BLOCKED_BY_MISSING_EVIDENCE = "BLOCKED_BY_MISSING_EVIDENCE"
    NOT_INVESTIGATED = "NOT_INVESTIGATED"


class DiscoveryModuleResult(BaseModel):
    module: str
    status: DiscoveryStatus
    findings: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    compatibility: str = "unknown"
    confidence: str = "unknown"
    unresolved_questions: list[str] = Field(default_factory=list)
    reasons_for_rejection: list[str] = Field(default_factory=list)
    recommended_next_investigation: str = ""


class RootAssessmentReport(BaseModel):
    device: DeviceProfile
    complete: bool
    modules: list[DiscoveryModuleResult] = Field(default_factory=list)
    recommended: list[RootAccessOption] = Field(default_factory=list)
    alternatives: list[RootAccessOption] = Field(default_factory=list)
    possible_unverified: list[RootAccessOption] = Field(default_factory=list)
    incompatible: list[RootAccessOption] = Field(default_factory=list)
    unavailable: list[RootAccessOption] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    recovery_plan: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    disclaimer: str = "Assessment only. No root, unlock or firmware mutation is performed."


class RootDiscoveryEngine:
    """Run independent, read-only discovery modules and group evidence."""

    def assess(self, device: DeviceProfile) -> RootAssessmentReport:
        modules = [
            self._manufacturer_unlock(device),
            self._fastboot(device),
            self._root_solutions(device),
            self._recovery(device),
            self._firmware(device),
            self._vulnerability_intelligence(device),
            self._existing_root(device),
        ]
        unresolved = sorted({
            question
            for module in modules
            for question in module.unresolved_questions
        })
        if device.model.value and device.build_fingerprint.value:
            model = device.model.value.lower()
            fingerprint = device.build_fingerprint.value.lower()
            model_token = model.replace("sm-", "")
            if model_token and model_token not in fingerprint:
                unresolved.append("Potential device model/build fingerprint conflict; exact variant must be verified")

        complete = all(module.status != DiscoveryStatus.NOT_INVESTIGATED for module in modules)
        no_root_mutations = RootAccessOption(
            id="no-root-standard-mode",
            title="Continue in Standard Mode",
            category="non-root",
            status="available",
            description="Coding, editor, terminal where supported, providers and remote workers remain available.",
            mutation_allowed=False,
        )

        shizuku_option = RootAccessOption(
            id="shizuku-wireless-adb",
            title="Shizuku / Wireless ADB",
            category="privileged_api",
            status="cataloged_user_authorized",
            description="Use explicit Android privileged-shell authorization without permanent root.",
            requirements=["Operator approval", "Shizuku or ADB authorization", "No destructive mutation"],
            mutation_allowed=False,
        )
        recovery_option = RootAccessOption(
            id="recovery-compatibility",
            title="Recovery and firmware compatibility",
            category="recovery",
            status="investigate",
            description="Verify exact recovery, stock firmware and external-host requirements before any consequential action.",
            requirements=["Exact build", "Stock firmware provenance", "Recovery availability"],
            risks=["Boot failure", "Data loss", "Anti-rollback"],
            mutation_allowed=False,
        )
        return RootAssessmentReport(
            device=device,
            complete=complete,
            modules=modules,
            recommended=[no_root_mutations],
            alternatives=[shizuku_option, recovery_option],
            possible_unverified=[],
            incompatible=[],
            unavailable=[],
            unresolved_questions=sorted(set(unresolved)),
            recovery_plan=[
                "Preserve the stock firmware and data backup",
                "Verify ADB/fastboot access",
                "Confirm the manufacturer recovery path",
                "Do not repeat failed mutation operations",
            ],
        )

    def _manufacturer_unlock(self, device: DeviceProfile) -> DiscoveryModuleResult:
        if not device.model.is_known or not device.device_codename.is_known:
            return DiscoveryModuleResult(
                module="manufacturer_unlock",
                status=DiscoveryStatus.BLOCKED_BY_MISSING_EVIDENCE,
                unresolved_questions=["Exact model, codename and region are required"],
                recommended_next_investigation="Collect exact model, codename and carrier/region",
            )
        setting = device.oem_unlock_setting.value
        if setting is None:
            return DiscoveryModuleResult(
                module="manufacturer_unlock",
                status=DiscoveryStatus.NOT_INVESTIGATED,
                unresolved_questions=["OEM unlock setting could not be queried"],
                recommended_next_investigation="Verify exact manufacturer policy and OEM unlock setting",
            )
        return DiscoveryModuleResult(
            module="manufacturer_unlock",
            status=DiscoveryStatus.POSSIBLE_UNVERIFIED,
            findings=[f"OEM unlock setting reported as {setting}"],
            evidence=[device.oem_unlock_setting.source],
            compatibility="Requires exact variant and official policy verification",
            confidence="reported",
            unresolved_questions=["Carrier restrictions and exact firmware eligibility"],
        )

    def _fastboot(self, device: DeviceProfile) -> DiscoveryModuleResult:
        value = device.fastboot_capabilities.value
        if value is None:
            return DiscoveryModuleResult(
                module="fastboot",
                status=DiscoveryStatus.NOT_INVESTIGATED,
                unresolved_questions=["Fastboot availability was not collected"],
                recommended_next_investigation="Check documented bootloader access read-only",
            )
        if value.startswith("fastboot_present"):
            status = DiscoveryStatus.POSSIBLE_UNVERIFIED
        elif value in {"fastboot_not_found"}:
            status = DiscoveryStatus.UNAVAILABLE
        else:
            status = DiscoveryStatus.BLOCKED_BY_MISSING_EVIDENCE
        return DiscoveryModuleResult(
            module="fastboot",
            status=status,
            findings=[value],
            evidence=[device.fastboot_capabilities.source],
            compatibility="Read-only capability only",
            confidence=device.fastboot_capabilities.confidence.value,
        )

    def _root_solutions(self, device: DeviceProfile) -> DiscoveryModuleResult:
        if not device.device_codename.is_known or not device.build_fingerprint.is_known:
            return DiscoveryModuleResult(
                module="root_solutions",
                status=DiscoveryStatus.BLOCKED_BY_MISSING_EVIDENCE,
                unresolved_questions=["Exact codename and build ID are required"],
                recommended_next_investigation="Collect exact firmware build and partition layout",
            )
        return DiscoveryModuleResult(
            module="root_solutions",
            status=DiscoveryStatus.POSSIBLE_UNVERIFIED,
            findings=["Established root projects require exact build and image verification"],
            compatibility="No exploit or package compatibility claim made",
            confidence="unknown",
            unresolved_questions=["Maintenance status and exact compatible image"],
            reasons_for_rejection=["No trusted exact-build root package was identified"],
        )

    def _recovery(self, device: DeviceProfile) -> DiscoveryModuleResult:
        if not device.device_codename.is_known:
            status = DiscoveryStatus.BLOCKED_BY_MISSING_EVIDENCE
        elif device.partition_info.is_known:
            status = DiscoveryStatus.POSSIBLE_UNVERIFIED
        else:
            status = DiscoveryStatus.NOT_INVESTIGATED
        return DiscoveryModuleResult(
            module="recovery",
            status=status,
            findings=["Recovery and restoration capability has not been physically verified"] if device.device_codename.is_known else [],
            evidence=[device.partition_info.source] if device.partition_info.is_known else [],
            compatibility="Exact recovery image and manufacturer procedure required",
            unresolved_questions=["Recovery availability and verified stock restoration path"],
        )

    def _firmware(self, device: DeviceProfile) -> DiscoveryModuleResult:
        if not device.build_fingerprint.is_known:
            return DiscoveryModuleResult(
                module="firmware",
                status=DiscoveryStatus.BLOCKED_BY_MISSING_EVIDENCE,
                unresolved_questions=["Build fingerprint and regional variant are required"],
            )
        return DiscoveryModuleResult(
            module="firmware",
            status=DiscoveryStatus.POSSIBLE_UNVERIFIED,
            findings=["Official firmware source was not verified in this assessment"],
            evidence=[device.build_fingerprint.source],
            compatibility="Exact image hash and rollback restrictions remain unverified",
            unresolved_questions=["Official firmware URL, hash, anti-rollback and rollback availability"],
        )

    def _vulnerability_intelligence(self, device: DeviceProfile) -> DiscoveryModuleResult:
        if not device.android_version.is_known or not device.kernel_version.is_known:
            return DiscoveryModuleResult(
                module="vulnerability_intelligence",
                status=DiscoveryStatus.BLOCKED_BY_MISSING_EVIDENCE,
                findings=["CVE applicability cannot be determined from incomplete Android/kernel data"],
                unresolved_questions=["Android version, kernel version and patch level"],
                reasons_for_rejection=["CVE applicability is not device-specific exploitability"],
            )
        report = VulnerabilityIntelligenceEngine().assess(device, [])
        status = DiscoveryStatus.POSSIBLE_UNVERIFIED
        if report.unresolved_questions:
            status = DiscoveryStatus.BLOCKED_BY_MISSING_EVIDENCE
        return DiscoveryModuleResult(
            module="vulnerability_intelligence",
            status=status,
            findings=["No exact advisory record was supplied; public CVE applicability remains unverified", "Exact exploitability is never inferred from CVE applicability"],
            evidence=[device.security_patch_level.source, device.kernel_version.source],
            compatibility="Research only; no payload execution",
            unresolved_questions=report.unresolved_questions or ["Independent corroboration and exact affected/fixed build range"],
        )

    def _existing_root(self, device: DeviceProfile) -> DiscoveryModuleResult:
        root_status = (device.root_status.value or "unknown").lower()
        magisk_status = (device.magisk_status.value or "unknown").lower()
        if root_status in {"uid0_verified", "rooted"}:
            status = DiscoveryStatus.VERIFIED_COMPATIBLE
            findings = ["UID 0 or working root indicator was detected"]
        elif root_status == "su_binary_present" or magisk_status == "magisk_present":
            status = DiscoveryStatus.POSSIBLE_UNVERIFIED
            findings = ["A root indicator or root manager was found; working elevated access is unverified"]
        else:
            status = DiscoveryStatus.UNAVAILABLE
            findings = ["No working root indicator was detected"]
        return DiscoveryModuleResult(
            module="existing_root",
            status=status,
            findings=findings,
            evidence=[device.root_status.source, device.magisk_status.source],
            confidence="verified" if status == DiscoveryStatus.VERIFIED_COMPATIBLE else "reported",
        )


class RootConsentManager:
    """Issue no consent for mutations until every confirmation is explicit."""

    def __init__(self) -> None:
        self._consents: dict[str, dict[str, Any]] = {}

    def request(
        self,
        operation_id: str,
        option_id: str,
        device_fingerprint: str,
        confirmed: bool,
        irreversible: bool = False,
        second_confirmation: bool = False,
        expires_at: datetime | None = None,
    ) -> dict[str, Any] | None:
        if not confirmed:
            return None
        if irreversible and not second_confirmation:
            return None
        expiry = expires_at or datetime.now(UTC) + timedelta(minutes=10)
        if expiry <= datetime.now(UTC):
            return None
        consent = {
            "operation_id": operation_id,
            "option_id": option_id,
            "device_fingerprint": device_fingerprint,
            "irreversible": irreversible,
            "confirmed_at": datetime.now(UTC).isoformat(),
            "expires_at": expiry.isoformat(),
        }
        self._consents[operation_id] = consent
        return consent

    def is_valid(self, operation_id: str) -> bool:
        consent = self._consents.get(operation_id)
        if not consent:
            return False
        return datetime.fromisoformat(consent["expires_at"]) > datetime.now(UTC)


class RootOperationCoordinator:
    """Coordinate operations through the existing durable root-operation subsystem."""

    def __init__(self, journal: Any | None = None) -> None:
        self._operations: set[str] = set()
        self.journal = journal

    def execute(
        self,
        operation_id: str,
        device_fingerprint: str,
        method_id: str,
        authorization: dict[str, Any] | None,
    ) -> "RootOperationResult":
        if operation_id in self._operations:
            if self.journal is not None:
                self.journal.record(operation_id, "CANCELLED", {"reason": "duplicate_operation"})
            return RootOperationResult(operation_id=operation_id, execution_state="DUPLICATE_BLOCKED", verification_state="NOT_RUN", recovery_instructions=["Stop; this operation was already submitted"])
        self._operations.add(operation_id)
        if self.journal is not None:
            contract = RootOperationContract(
                operation_id=operation_id,
                device_id=device_fingerprint,
                device_fingerprint=device_fingerprint,
                operation_type="registered_root_operation",
                method_id=method_id,
                procedure_id=method_id,
                procedure_version="1",
                exact_device_variant="unknown",
                expected_firmware="unknown",
                prerequisites=["verified procedure", "local authorization"],
                destructive_operation=True,
            )
            if not self.journal.begin(contract):
                return RootOperationResult(operation_id=operation_id, execution_state="DUPLICATE_BLOCKED", verification_state="NOT_RUN", recovery_instructions=["Stop; durable journal already contains this operation"])
            self.journal.record(operation_id, "WAITING_FOR_USER", {"device_fingerprint": device_fingerprint, "method_id": method_id})
        if authorization is None:
            return RootOperationResult(operation_id=operation_id, execution_state="BLOCKED", verification_state="NOT_RUN", recovery_instructions=["Obtain explicit local confirmation before retry"])
        if self.journal is not None:
            self.journal.record(operation_id, "BLOCKED", {"reason": "no_mutating_root_operation_backend"})
        return RootOperationResult(operation_id=operation_id, execution_state="BLOCKED", verification_state="NOT_RUN", recovery_instructions=["No mutating root operation backend is enabled"])


class RootOperationResult(BaseModel):
    operation_id: str
    execution_state: str
    verification_state: str
    recovery_instructions: list[str] = Field(default_factory=list)


class RootAuditLogger:
    """Hash-chain audit records for consent and operation decisions."""

    def __init__(self) -> None:
        self._records: list[dict[str, Any]] = []
        self._last_hash = "0" * 64

    def append(self, event: str, details: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "event": event,
            "details": details,
            "timestamp": datetime.now(UTC).isoformat(),
            "previous_hash": self._last_hash,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        record_hash = hashlib.sha256(encoded).hexdigest()
        record = {**payload, "record_hash": record_hash}
        self._records.append(record)
        self._last_hash = record_hash
        return record

    def verify(self) -> bool:
        previous = "0" * 64
        for record in self._records:
            if record["previous_hash"] != previous:
                return False
            payload = {
                "event": record["event"],
                "details": record["details"],
                "timestamp": record["timestamp"],
                "previous_hash": record["previous_hash"],
            }
            encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
            if hashlib.sha256(encoded).hexdigest() != record["record_hash"]:
                return False
            previous = record["record_hash"]
        return True


class FailureClassification(str, Enum):
    RECOVERABLE = "RECOVERABLE"
    RECOVERY_REQUIRES_USER_ACTION = "RECOVERY_REQUIRES_USER_ACTION"
    RECOVERY_REQUIRES_EXTERNAL_HOST = "RECOVERY_REQUIRES_EXTERNAL_HOST"
    RECOVERY_REQUIRES_MANUFACTURER_SERVICE = "RECOVERY_REQUIRES_MANUFACTURER_SERVICE"
    RECOVERY_UNCERTAIN = "RECOVERY_UNCERTAIN"
    UNRECOVERABLE_KNOWN = "UNRECOVERABLE_KNOWN"


class RootRecoveryEngine:
    def classify(self, failure: str, recovery_available: bool) -> FailureClassification:
        failure = failure.strip().lower()
        if failure in {"restore_failed", "flash_failed", "partition_restore_failed"}:
            return FailureClassification.RECOVERY_REQUIRES_USER_ACTION
        if failure in {"adb_offline", "fastboot_not_visible", "external_host_required"}:
            if recovery_available:
                return FailureClassification.RECOVERY_REQUIRES_EXTERNAL_HOST
            return FailureClassification.RECOVERY_REQUIRES_EXTERNAL_HOST
        if failure in {"bootloop", "soft_brick"}:
            return FailureClassification.RECOVERABLE if recovery_available else FailureClassification.RECOVERY_REQUIRES_USER_ACTION
        if failure in {"manufacturer_only", "hardware_damage"}:
            return FailureClassification.RECOVERY_REQUIRES_MANUFACTURER_SERVICE
        return FailureClassification.RECOVERY_UNCERTAIN
