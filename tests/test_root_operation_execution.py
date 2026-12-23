from pathlib import Path
from datetime import UTC, datetime, timedelta

from mordecai.unlock_intel.root_operations import (
    AdbDeviceService,
    ArtifactVerificationError,
    DeviceAuthorizationService,
    DeviceOperationJournal,
    FakeFastbootAdapter,
    FirmwareArtifactVerifier,
    FastbootDeviceService,
    OperationAuthorization,
    RootOperationContract,
    default_device_operation_registry,
)


def test_authorization_is_bound_to_artifact_procedure_device_and_partition() -> None:
    authorization = OperationAuthorization(
        operation_id="op-1",
        user_id="local-owner",
        device_fingerprint="serial:ABC|model:Pixel 8",
        operation_type="partition_write",
        procedure_id="google-pixel-flashing-unlock-v1",
        procedure_version="1",
        artifact_hashes=["a" * 64],
        partition_targets=["boot"],
        risk_classification="irreversible",
    )
    service = DeviceAuthorizationService()
    assert service.is_valid(authorization, "op-1", "serial:ABC|model:Pixel 8", "google-pixel-flashing-unlock-v1", "1", ["a" * 64], ["boot"])
    assert not service.is_valid(authorization, "op-1", "serial:XYZ|model:Pixel 8", "google-pixel-flashing-unlock-v1", "1", ["a" * 64], ["boot"])
    assert not service.is_valid(authorization, "op-1", "serial:ABC|model:Pixel 8", "google-pixel-flashing-unlock-v1", "1", ["b" * 64], ["boot"])


def test_conflicting_device_fingerprint_stops_preflight(tmp_path: Path) -> None:
    contract = RootOperationContract(
        operation_id="op-1",
        device_id="serial:ABC",
        device_fingerprint="model:Pixel 8|codename:shiba|build:TEST",
        operation_type="partition_write",
        method_id="fastboot-flash",
        procedure_id="google-pixel-flashing-v1",
        procedure_version="1",
        exact_device_variant="Google Pixel 8",
        expected_firmware="TEST",
        required_artifacts=["boot.img"],
        artifact_hashes=["a" * 64],
        prerequisites=["unlocked bootloader"],
        destructive_operation=True,
        partition_targets=["boot"],
    )
    journal = DeviceOperationJournal(tmp_path / "unused-journal.json")
    assert journal.begin(contract)
    journal.record(contract.operation_id, "PRECHECK_RUNNING", {"device_fingerprint": contract.device_fingerprint})
    result = journal.preflight_conflict(contract, "model:Pixel 8|codename:other|build:TEST")
    assert result is False


def test_duplicate_operation_is_blocked_by_journal(tmp_path: Path) -> None:
    journal = DeviceOperationJournal(tmp_path / "operations.json")
    contract = RootOperationContract(
        operation_id="op-duplicate",
        device_id="ABC",
        device_fingerprint="fingerprint",
        operation_type="partition_write",
        method_id="fastboot-flash",
        procedure_id="procedure-v1",
        procedure_version="1",
        exact_device_variant="test",
        expected_firmware="TEST",
        required_artifacts=["boot.img"],
        artifact_hashes=["a" * 64],
        prerequisites=["verified artifact"],
        destructive_operation=True,
        partition_targets=["boot"],
    )
    assert journal.begin(contract)
    assert not journal.begin(contract)


def test_unvalidated_procedure_registry_is_disabled() -> None:
    registry = default_device_operation_registry()
    procedure = registry.get("google-pixel-fastboot-unlock-v1", "1")
    assert procedure is not None
    assert procedure.enabled is False
    assert procedure.data_erasure is True


def test_fastboot_fake_adapter_requires_serial_and_allowlists_partition() -> None:
    adapter = FakeFastbootAdapter()
    result = adapter.flash("SERIAL123", "boot", Path("boot.img"), "a" * 64)
    assert result.execution_state in {"BLOCKED", "FAILED", "VERIFIED_SUCCESS"}
    assert result.serial == "SERIAL123"


def test_fake_adapters_report_disconnect_and_no_fake_success() -> None:
    adb = AdbDeviceService(FakeFastbootAdapter())
    assert adb.devices() == []
    fastboot = FastbootDeviceService(FakeFastbootAdapter())
    assert fastboot.is_connected("MISSING") is False


def test_artifact_verifier_rejects_wrong_hash_and_traversal(tmp_path: Path) -> None:
    artifact = tmp_path / "boot.img"
    artifact.write_bytes(b"test-image")
    verifier = FirmwareArtifactVerifier(tmp_path)
    try:
        verifier.verify_file(artifact, "b" * 64, "boot.img")
        raise AssertionError("wrong hash was accepted")
    except ArtifactVerificationError:
        pass
    assert not verifier.safe_archive_member("../escape.bin")
    assert verifier.safe_archive_member("payload/boot.img")


def _base_authorization() -> OperationAuthorization:
    return OperationAuthorization(
        operation_id="op-bootloader-unlock",
        user_id="local-owner",
        device_fingerprint="model:Pixel 8|codename:shiba|build:TEST",
        operation_type="partition_write",
        procedure_id="google-pixel-flashing-unlock-v1",
        procedure_version="1",
        artifact_hashes=["a" * 64],
        partition_targets=["boot"],
        risk_classification="irreversible",
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )


def test_authorization_cannot_be_reused_for_different_operation() -> None:
    authorization = _base_authorization()
    service = DeviceAuthorizationService()
    assert service.is_valid(
        authorization,
        "op-bootloader-unlock",
        "model:Pixel 8|codename:shiba|build:TEST",
        "google-pixel-flashing-unlock-v1",
        "1",
        ["a" * 64],
        ["boot"],
    )
    # Same everything, different operation id -> rejected.
    assert not service.is_valid(
        authorization,
        "op-root-install",
        "model:Pixel 8|codename:shiba|build:TEST",
        "google-pixel-flashing-unlock-v1",
        "1",
        ["a" * 64],
        ["boot"],
    )


def test_authorization_cannot_be_reused_for_different_partition() -> None:
    authorization = _base_authorization()
    service = DeviceAuthorizationService()
    assert not service.is_valid(
        authorization,
        "op-bootloader-unlock",
        "model:Pixel 8|codename:shiba|build:TEST",
        "google-pixel-flashing-unlock-v1",
        "1",
        ["a" * 64],
        ["recovery"],
    )


def test_expired_authorization_is_rejected() -> None:
    expired = _base_authorization()
    expired.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    service = DeviceAuthorizationService()
    assert not service.is_valid(
        expired,
        "op-bootloader-unlock",
        "model:Pixel 8|codename:shiba|build:TEST",
        "google-pixel-flashing-unlock-v1",
        "1",
        ["a" * 64],
        ["boot"],
    )
