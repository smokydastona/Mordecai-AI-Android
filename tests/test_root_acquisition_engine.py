from datetime import UTC, datetime, timedelta

from mordecai.unlock_intel.models import (
    Confidence,
    DeviceField,
    DeviceProfile,
)
from mordecai.unlock_intel.root_engine import (
    FailureClassification,
    RootConsentManager,
    RootDiscoveryEngine,
    RootOperationCoordinator,
    RootAuditLogger,
    RootRecoveryEngine,
)


def known(value: str, source: str = "test") -> DeviceField:
    return DeviceField(value=value, source=source, confidence=Confidence.VERIFIED)


def test_complete_profile_missing_values_remain_unknown() -> None:
    profile = DeviceProfile()
    engine = RootDiscoveryEngine()
    report = engine.assess(profile)

    assert report.complete is False
    assert report.modules
    assert all(module.status.value != "VERIFIED_COMPATIBLE" or module.findings for module in report.modules)
    assert [option.id for option in report.recommended] == ["no-root-standard-mode"]
    assert all(option.mutation_allowed is False for option in report.recommended)


def test_exact_fingerprint_conflict_is_reported() -> None:
    profile = DeviceProfile(
        model=known("SM-G970F"),
        device_codename=known("beyond0lte"),
        build_fingerprint=known("samsung/beyond0lte/random/other:16/BUILD:1"),
    )
    report = RootDiscoveryEngine().assess(profile)

    assert any("conflict" in item.lower() or "exact" in item.lower() for item in report.unresolved_questions)


def test_consent_cancellation_and_expiration() -> None:
    manager = RootConsentManager()
    consent = manager.request(
        operation_id="unlock-1",
        option_id="official-oem-unlock",
        device_fingerprint="test-device",
        confirmed=False,
    )
    assert consent is None

    consent = manager.request(
        operation_id="unlock-2",
        option_id="official-oem-unlock",
        device_fingerprint="test-device",
        confirmed=True,
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
    )
    assert consent is None


def test_destructive_requires_second_confirmation() -> None:
    manager = RootConsentManager()
    consent = manager.request(
        operation_id="flash-1",
        option_id="flash-boot",
        device_fingerprint="test-device",
        confirmed=True,
        irreversible=True,
        second_confirmation=False,
    )
    assert consent is None


def test_duplicate_operation_is_blocked() -> None:
    coordinator = RootOperationCoordinator()
    result = coordinator.execute("unlock-1", "SM-G970F", "official-oem-unlock", authorization=None)
    assert result.execution_state == "BLOCKED"


def test_mutating_operation_never_executes_without_verification() -> None:
    coordinator = RootOperationCoordinator()
    first = coordinator.execute("flash-1", "test-device", "flash-boot", authorization={"confirmed": True})
    second = coordinator.execute("flash-1", "test-device", "flash-boot", authorization={"confirmed": True})

    assert first.execution_state == "BLOCKED"
    assert second.execution_state == "DUPLICATE_BLOCKED"


def test_root_assessment_groups_recovery_and_standard_mode() -> None:
    profile = DeviceProfile(
        model=known("SM-G970F"),
        device_codename=known("beyond0lte"),
        build_fingerprint=known("samsung/beyond0lte/beyond0:10/TEST:user/release-keys"),
        bootloader_state=known("locked", "getprop:test"),
        oem_unlock_setting=known("1", "settings:test"),
        root_status=known("not_detected", "su_path_scan"),
    )
    report = RootDiscoveryEngine().assess(profile)

    assert [option.id for option in report.recommended] == ["no-root-standard-mode"]
    assert any(option.category == "privileged_api" for option in report.alternatives)
    assert any("recovery" in question.lower() or "firmware" in question.lower() for question in report.unresolved_questions)


def test_audit_log_integrity_is_hash_chained() -> None:
    audit = RootAuditLogger()
    audit.append("consent_requested", {"operation_id": "unlock-1"})
    audit.append("operation_blocked", {"operation_id": "unlock-1", "reason": "no_mutation_backend"})
    assert audit.verify() is True


def test_recovery_classifies_bootloop_and_failed_restore() -> None:
    recovery = RootRecoveryEngine()
    assert recovery.classify("bootloop", recovery_available=True) is FailureClassification.RECOVERABLE
    assert recovery.classify("adb_offline", recovery_available=False) is FailureClassification.RECOVERY_REQUIRES_EXTERNAL_HOST
    assert recovery.classify("restore_failed", recovery_available=True) is FailureClassification.RECOVERY_REQUIRES_USER_ACTION
