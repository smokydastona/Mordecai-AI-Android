from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import uuid
from datetime import UTC, datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field

from mordecai.unlock_intel.pydantic_compat import to_json_dict


class OperationExecutionState(str, Enum):
    DISCOVERED = "DISCOVERED"
    WAITING_FOR_DEVICE = "WAITING_FOR_DEVICE"
    WAITING_FOR_USER = "WAITING_FOR_USER"
    PRECHECK_RUNNING = "PRECHECK_RUNNING"
    PRECHECK_FAILED = "PRECHECK_FAILED"
    READY = "READY"
    AUTHORIZED = "AUTHORIZED"
    ARTIFACT_ACQUISITION = "ARTIFACT_ACQUISITION"
    ARTIFACT_VERIFICATION = "ARTIFACT_VERIFICATION"
    EXECUTION_PENDING = "EXECUTION_PENDING"
    EXECUTING = "EXECUTING"
    DEVICE_REBOOTING = "DEVICE_REBOOTING"
    RECONNECTING = "RECONNECTING"
    POSTCHECK_RUNNING = "POSTCHECK_RUNNING"
    VERIFIED_SUCCESS = "VERIFIED_SUCCESS"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
    UNKNOWN = "UNKNOWN"


class RootOperationContract(BaseModel):
    operation_id: str
    device_id: str
    device_fingerprint: str
    operation_type: str
    method_id: str
    procedure_id: str
    procedure_version: str
    exact_device_variant: str
    expected_firmware: str
    required_artifacts: list[str] = Field(default_factory=list)
    artifact_hashes: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    preflight_result: dict[str, Any] = Field(default_factory=dict)
    authorization_id: str = ""
    authorization_expiry: datetime | None = None
    destructive_operation: bool = False
    execution_state: OperationExecutionState = OperationExecutionState.DISCOVERED
    execution_evidence: dict[str, Any] = Field(default_factory=dict)
    post_operation_state: str = "UNKNOWN"
    recovery_plan: list[str] = Field(default_factory=list)
    audit_reference: str = ""
    partition_targets: list[str] = Field(default_factory=list)


class OperationAuthorization(BaseModel):
    authorization_id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    operation_id: str
    user_id: str
    device_fingerprint: str
    operation_type: str
    procedure_id: str
    procedure_version: str
    artifact_hashes: list[str] = Field(default_factory=list)
    partition_targets: list[str] = Field(default_factory=list)
    risk_classification: str = "destructive"
    confirmed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    expires_at: datetime = Field(default_factory=lambda: datetime.now(UTC) + timedelta(minutes=10))


class DeviceAuthorizationService:
    def is_valid(
        self,
        authorization: OperationAuthorization,
        operation_id: str,
        device_fingerprint: str,
        procedure_id: str,
        procedure_version: str,
        artifact_hashes: list[str],
        partition_targets: list[str],
    ) -> bool:
        if authorization.operation_id != operation_id:
            return False
        if authorization.device_fingerprint != device_fingerprint:
            return False
        if authorization.procedure_id != procedure_id or authorization.procedure_version != procedure_version:
            return False
        if sorted(authorization.artifact_hashes) != sorted(artifact_hashes):
            return False
        if sorted(authorization.partition_targets) != sorted(partition_targets):
            return False
        return authorization.expires_at > datetime.now(UTC)


class ProcedureRecord(BaseModel):
    procedure_id: str
    procedure_version: str
    manufacturer: str
    method_id: str
    operation_type: str
    supported_device_variants: list[str] = Field(default_factory=list)
    supported_bootloader_versions: list[str] = Field(default_factory=list)
    official_documentation_urls: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    operator_instructions: list[str] = Field(default_factory=list)
    destructive_operation: bool = True
    data_erasure: bool = False
    expected_state: str = "UNKNOWN"
    verification_procedure: str = ""
    known_limitations: list[str] = Field(default_factory=list)
    enabled: bool = False


class DeviceOperationRegistry:
    def __init__(self) -> None:
        self._procedures: dict[str, ProcedureRecord] = {}

    def register(self, procedure: ProcedureRecord) -> None:
        key = (procedure.procedure_id, procedure.procedure_version)
        if key in self._procedures:
            raise KeyError("procedure version already registered")
        self._procedures[f"{key[0]}:{key[1]}"] = procedure

    def get(self, procedure_id: str, procedure_version: str) -> ProcedureRecord | None:
        return self._procedures.get(f"{procedure_id}:{procedure_version}")

    def all(self) -> list[ProcedureRecord]:
        return list(self._procedures.values())


def default_device_operation_registry() -> DeviceOperationRegistry:
    """Return registry entries that remain disabled until physical validation."""
    registry = DeviceOperationRegistry()
    registry.register(ProcedureRecord(
        procedure_id="google-pixel-fastboot-unlock-v1",
        procedure_version="1",
        manufacturer="Google",
        method_id="fastboot-flashing-unlock",
        operation_type="bootloader_unlock",
        official_documentation_urls=["https://source.android.com/docs/core/architecture/bootloader/locking_unlocking"],
        prerequisites=["Exact model and regional variant verified", "OEM unlocking enabled", "Backup and recovery plan confirmed"],
        operator_instructions=["Do not proceed until device-specific instructions match this exact unit"],
        destructive_operation=True,
        data_erasure=True,
        expected_state="Bootloader unlocked; exact device state requires postcheck",
        verification_procedure="Reconnect fastboot and independently query unlocked/getvar state",
        known_limitations=["Not enabled until physical-device procedure evidence exists"],
        enabled=False,
    ))
    return registry


class PreflightResult(BaseModel):
    ok: bool
    state: str
    blockers: list[str] = Field(default_factory=list)
    evidence: dict[str, Any] = Field(default_factory=dict)


class DeviceOperationPreflight:
    def evaluate(
        self,
        contract: RootOperationContract,
        actual_device_fingerprint: str,
        procedure: ProcedureRecord | None,
        artifact_hashes: list[str],
    ) -> PreflightResult:
        blockers: list[str] = []
        if contract.device_fingerprint != actual_device_fingerprint:
            blockers.append("Device fingerprint conflict")
        if procedure is None:
            blockers.append("Procedure is not registered")
        elif not procedure.enabled:
            blockers.append("Procedure is not enabled for execution")
        elif contract.exact_device_variant not in procedure.supported_device_variants:
            blockers.append("Exact device variant is not supported by procedure")
        if not contract.artifact_hashes or contract.artifact_hashes != artifact_hashes:
            blockers.append("Artifact hashes are missing or changed")
        if not contract.partition_targets and contract.operation_type == "partition_write":
            blockers.append("Partition targets are missing")
        return PreflightResult(
            ok=not blockers,
            state="READY" if not blockers else "PRECHECK_FAILED",
            blockers=blockers,
            evidence={"actual_device_fingerprint": actual_device_fingerprint, "expected": contract.device_fingerprint},
        )


class DeviceOperationJournal:
    def __init__(self, state_path: Path):
        self.state_path = state_path.resolve()
        self.state_path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict[str, Any]:
        if not self.state_path.exists():
            return {"operations": {}, "transitions": []}
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"operations": {}, "transitions": [], "corrupt": True}

    def _save(self, payload: dict[str, Any]) -> None:
        temp = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        temp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temp.replace(self.state_path)

    def begin(self, contract: RootOperationContract) -> bool:
        payload = self._load()
        if contract.operation_id in payload["operations"]:
            return False
        payload["operations"][contract.operation_id] = to_json_dict(contract)
        payload["transitions"].append({
            "operation_id": contract.operation_id,
            "state": "DISCOVERED",
            "timestamp": datetime.now(UTC).isoformat(),
        })
        self._save(payload)
        return True

    def record(self, operation_id: str, state: str, evidence: dict[str, Any] | None = None) -> None:
        payload = self._load()
        if operation_id not in payload["operations"]:
            raise KeyError("operation not found")
        payload["operations"][operation_id]["execution_state"] = state
        if evidence:
            payload["operations"][operation_id]["execution_evidence"] = evidence
        payload["transitions"].append({
            "operation_id": operation_id,
            "state": state,
            "timestamp": datetime.now(UTC).isoformat(),
        })
        self._save(payload)

    def preflight_conflict(self, contract: RootOperationContract, actual_device_fingerprint: str) -> bool:
        return contract.device_fingerprint == actual_device_fingerprint


class ArtifactVerificationError(RuntimeError):
    pass


class FirmwareArtifactVerifier:
    def __init__(self, staging_root: Path, maximum_bytes: int = 8 * 1024 * 1024 * 1024):
        self.staging_root = staging_root.resolve()
        self.staging_root.mkdir(parents=True, exist_ok=True)
        self.maximum_bytes = maximum_bytes

    def sha256(self, path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            while chunk := handle.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()

    def verify_file(self, path: Path, expected_sha256: str, artifact_name: str) -> str:
        candidate = path.resolve()
        if candidate != self.staging_root and self.staging_root not in candidate.parents:
            raise ArtifactVerificationError("Artifact is outside staging root")
        if not candidate.is_file():
            raise ArtifactVerificationError("Artifact is missing")
        if candidate.stat().st_size > self.maximum_bytes:
            raise ArtifactVerificationError("Artifact exceeds size limit")
        actual = self.sha256(candidate)
        if actual.lower() != expected_sha256.lower():
            raise ArtifactVerificationError("SHA-256 mismatch")
        if candidate.name != artifact_name:
            raise ArtifactVerificationError("Artifact name mismatch")
        return actual

    def safe_archive_member(self, member_name: str) -> bool:
        normalized = member_name.replace("\\", "/")
        if normalized.startswith("/") or ".." in Path(normalized).parts:
            return False
        return bool(normalized)


class FirmwareAcquisitionService:
    def __init__(self, staging_root: Path, expected_sources: tuple[str, ...] = (), maximum_bytes: int = 8 * 1024 * 1024 * 1024):
        self.verifier = FirmwareArtifactVerifier(staging_root, maximum_bytes)
        self.staging_root = staging_root.resolve()
        self.expected_sources = tuple(expected_sources)

    def acquire(self, source_url: str, artifact_name: str, expected_sha256: str, timeout_seconds: int = 30) -> dict[str, Any]:
        parsed = urlparse(source_url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ArtifactVerificationError("Only HTTPS firmware sources are accepted")
        if self.expected_sources and not any(parsed.hostname.endswith(host) for host in self.expected_sources):
            raise ArtifactVerificationError("Firmware source host is not allowlisted")
        staging = self.staging_root / "downloads"
        staging.mkdir(parents=True, exist_ok=True)
        target = staging / artifact_name
        if not target.name == artifact_name or Path(artifact_name).name != artifact_name:
            raise ArtifactVerificationError("Unsafe artifact name")

        temp = target.with_suffix(target.suffix + ".part")
        request = Request(source_url, headers={"User-Agent": "Mordecai-Verified-Artifact/1"})
        downloaded = 0
        try:
            with urlopen(request, timeout=timeout_seconds) as response:
                final_url = response.geturl()
                final = urlparse(final_url)
                if final.scheme != "https":
                    raise ArtifactVerificationError("Redirect left HTTPS")
                if self.expected_sources and not any(final.hostname.endswith(host) for host in self.expected_sources):
                    raise ArtifactVerificationError("Redirect host is not allowlisted")
                content_length = response.headers.get("Content-Length")
                if content_length and int(content_length) > self.verifier.maximum_bytes:
                    raise ArtifactVerificationError("Artifact exceeds size limit")
                with temp.open("wb") as handle:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        downloaded += len(chunk)
                        if downloaded > self.verifier.maximum_bytes:
                            raise ArtifactVerificationError("Artifact exceeds size limit")
                        handle.write(chunk)
        except ArtifactVerificationError:
            temp.unlink(missing_ok=True)
            raise
        except Exception as error:
            temp.unlink(missing_ok=True)
            raise ArtifactVerificationError(f"Artifact acquisition failed: {error}")

        temp.replace(target)
        sha256 = self.verifier.verify_file(target, expected_sha256, artifact_name)
        return {"source_url": source_url, "final_url": final_url, "artifact_name": artifact_name, "sha256": sha256, "bytes": target.stat().st_size}


class PlatformToolsAdapter(Protocol):
    def fastboot_devices(self) -> list[str]: ...
    def fastboot_getvar(self, serial: str, name: str) -> str | None: ...


class FakeFastbootAdapter:
    def fastboot_devices(self) -> list[str]:
        return []

    def fastboot_getvar(self, serial: str, name: str) -> str | None:
        return None

    def flash(self, serial: str, partition: str, artifact: Path, expected_hash: str) -> "FastbootExecutionResult":
        if not serial:
            return FastbootExecutionResult(serial="", execution_state="BLOCKED", post_state="UNKNOWN", detail="Serial is required")
        if partition not in {"boot", "recovery", "vbmeta", "init_boot"}:
            return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="Partition is not allowlisted")
        if not artifact.is_file():
            return FastbootExecutionResult(serial=serial, execution_state="FAILED", post_state="UNKNOWN", detail="Artifact missing")
        return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="No physical device execution backend enabled")


class FastbootExecutionResult(BaseModel):
    serial: str
    execution_state: str
    post_state: str
    detail: str


class AdbDeviceService:
    def __init__(self, adapter: PlatformToolsAdapter):
        self.adapter = adapter

    def devices(self) -> list[str]:
        return self.adapter.fastboot_devices()


class FastbootDeviceService:
    def __init__(self, adapter: PlatformToolsAdapter):
        self.adapter = adapter

    def is_connected(self, serial: str) -> bool:
        return serial in self.adapter.fastboot_devices()

    def getvar(self, serial: str, name: str) -> str | None:
        if not serial:
            return None
        return self.adapter.fastboot_getvar(serial, name)


class RealPlatformToolsAdapter:
    def __init__(self, adb_path: str | None = None, fastboot_path: str | None = None, mutation_enabled: bool = False):
        self.mutation_enabled = mutation_enabled
        sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or ""
        candidates = (Path(sdk) / "platform-tools") if sdk else Path("")
        self.adb_path = adb_path or shutil.which("adb") or (str(candidates / ("adb.exe" if os.name == "nt" else "adb")) if candidates else None)
        self.fastboot_path = fastboot_path or shutil.which("fastboot") or (str(candidates / ("fastboot.exe" if os.name == "nt" else "fastboot")) if candidates else None)

    def _binary(self, path: str | None) -> str | None:
        if not path:
            return None
        candidate = Path(path)
        if not candidate.is_file():
            return None
        return str(candidate.resolve())

    def fastboot_devices(self) -> list[str]:
        binary = self._binary(self.fastboot_path)
        if not binary:
            return []
        result = subprocess.run([binary, "devices"], text=True, capture_output=True, timeout=10, check=False)
        if result.returncode != 0:
            return []
        return [line.split()[0] for line in result.stdout.splitlines() if line.strip()]

    def fastboot_getvar(self, serial: str, name: str) -> str | None:
        binary = self._binary(self.fastboot_path)
        if not binary or not serial:
            return None
        result = subprocess.run([binary, "-s", serial, "getvar", name], text=True, capture_output=True, timeout=10, check=False)
        if result.returncode != 0:
            return None
        value = (result.stdout + result.stderr).strip()
        return value or None

    def flash(self, serial: str, partition: str, artifact: Path, expected_hash: str) -> FastbootExecutionResult:
        if not self.mutation_enabled:
            return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="Mutating Platform Tools adapter is disabled")
        if partition not in allowed_partitions:
            return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="Partition is not allowlisted")
        binary = self._binary(self.fastboot_path)
        if not binary:
            return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="fastboot unavailable")
        if not serial:
            return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="Serial is required")
        if not artifact.is_file():
            return FastbootExecutionResult(serial=serial, execution_state="FAILED", post_state="UNKNOWN", detail="Artifact missing")
        verifier = FirmwareArtifactVerifier(artifact.parent)
        try:
            verifier.verify_file(artifact, expected_hash, artifact.name)
        except ArtifactVerificationError as exc:
            return FastbootExecutionResult(serial=serial, execution_state="FAILED", post_state="UNKNOWN", detail=str(exc))
        if serial not in self.fastboot_devices():
            return FastbootExecutionResult(serial=serial, execution_state="FAILED", post_state="UNKNOWN", detail="Device disconnected before execution")
        result = subprocess.run(
            [binary, "-s", serial, "flash", partition, str(artifact.resolve())],
            text=True,
            capture_output=True,
            timeout=600,
            check=False,
        )
        state = "EXECUTING" if result.returncode == 0 else "FAILED"
        return FastbootExecutionResult(
            serial=serial,
            execution_state=state,
            post_state="UNKNOWN",
            detail=(result.stderr.strip() or result.stdout.strip() or "Fastboot flash process completed")[:4000],
        )

    def unlock(self, serial: str, procedure: ProcedureRecord) -> dict[str, Any]:
        if not self.mutation_enabled:
            return {"execution_state": "BLOCKED", "verification_state": "UNKNOWN", "detail": "Mutating Platform Tools adapter is disabled"}
        if procedure.method_id != "fastboot-flashing-unlock":
            return {"execution_state": "BLOCKED", "verification_state": "UNKNOWN", "detail": "Unlock method is not registered"}
        binary = self._binary(self.fastboot_path)
        if not binary or not serial:
            return {"execution_state": "BLOCKED", "verification_state": "UNKNOWN", "detail": "fastboot or serial unavailable"}
        if serial not in self.fastboot_devices():
            return {"execution_state": "FAILED", "verification_state": "UNKNOWN", "detail": "Device disconnected before unlock"}
        result = subprocess.run(
            [binary, "-s", serial, "flashing", "unlock"],
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        return {
            "execution_state": "EXECUTING" if result.returncode == 0 else "FAILED",
            "verification_state": "UNKNOWN",
            "detail": (result.stderr.strip() or result.stdout.strip() or "Fastboot unlock process completed")[:4000],
        }


class DeviceStateVerifier:
    def verify_bootloader(self, fastboot: FastbootDeviceService, serial: str) -> dict[str, Any]:
        if not fastboot.is_connected(serial):
            return {"classification": "UNKNOWN", "detail": "Device not connected"}
        unlocked = fastboot.getvar(serial, "unlocked")
        return {"classification": "VERIFIED_SUCCESS" if unlocked and "yes" in unlocked.lower() else "UNKNOWN", "unlocked": unlocked}


class PartitionOperationService:
    def execute(
        self,
        adapter: Any,
        serial: str,
        partition: str,
        artifact: Path,
        expected_hash: str,
    ) -> FastbootExecutionResult:
        if partition not in allowed_partitions:
            return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="Partition is not allowlisted")
        if not serial:
            return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="Serial is required")
        if not hasattr(adapter, "flash"):
            return FastbootExecutionResult(serial=serial, execution_state="BLOCKED", post_state="UNKNOWN", detail="Mutating adapter unavailable")
        return adapter.flash(serial, partition, artifact, expected_hash)


allowed_partitions = frozenset({"boot", "recovery", "vbmeta", "init_boot", "vendor_boot"})


class BootloaderUnlockService:
    def __init__(self, registry: DeviceOperationRegistry, adapter: PlatformToolsAdapter):
        self.registry = registry
        self.adapter = adapter

    def execute(
        self,
        serial: str,
        contract: RootOperationContract,
        authorization: OperationAuthorization,
        authorization_service: DeviceAuthorizationService,
    ) -> dict[str, Any]:
        procedure = self.registry.get(contract.procedure_id, contract.procedure_version)
        if procedure is None or not procedure.enabled:
            return {"execution_state": "BLOCKED", "verification_state": "UNKNOWN", "detail": "No enabled manufacturer unlock procedure"}
        if not authorization_service.is_valid(
            authorization,
            contract.operation_id,
            contract.device_fingerprint,
            contract.procedure_id,
            contract.procedure_version,
            contract.artifact_hashes,
            contract.partition_targets,
        ):
            return {"execution_state": "BLOCKED", "verification_state": "UNKNOWN", "detail": "Authorization context mismatch or expired"}
        if not hasattr(self.adapter, "unlock"):
            return {"execution_state": "BLOCKED", "verification_state": "UNKNOWN", "detail": "No verified unlock adapter is enabled"}
        return self.adapter.unlock(serial, procedure)
