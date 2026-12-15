"""Tests for the Unlock Intelligence subsystem.

These tests verify honest feasibility reporting: missing evidence
must say 'unknown', contradictions must be flagged, and no code
path may claim an unlock route without evidence.
"""

from mordecai.unlock_intel.capability_profiles import (
    GALAXY_S10E_PROFILE,
    profile_for_codename,
)
from mordecai.unlock_intel.models import (
    Confidence,
    DeviceField,
    DeviceProfile,
    EvidenceClassification,
    FeasibilityClassification,
    ResearchRecord,
)
from mordecai.unlock_intel.research import UnlockResearcher, assess_device


def _known(value: str, source: str = "getprop:test") -> DeviceField:
    return DeviceField(value=value, source=source, confidence=Confidence.VERIFIED)


def test_empty_profile_assesses_as_no_verified_route() -> None:
    report = assess_device(DeviceProfile())
    assert report.classification is FeasibilityClassification.NO_VERIFIED_UNLOCK_ROUTE
    assert "not proof" in report.summary.lower() or "investigation" in report.summary.lower()


def test_unknown_fields_stay_unknown_not_guessed() -> None:
    profile = DeviceProfile()
    assert profile.model.value is None
    assert profile.bootloader_state.confidence is Confidence.UNKNOWN
    assert profile.summary()["model"] is None


def test_root_does_not_prove_bootloader_state() -> None:
    profile = DeviceProfile(
        model=_known("SM-G970F"),
        device_codename=_known("beyond0lte"),
        root_status=_known("su_binary_present"),
        bootloader_state=_known("locked"),
    )
    report = assess_device(profile)
    assert any("root does not prove" in c.lower() for c in report.contradictions)


def test_oem_setting_does_not_prove_unlockability() -> None:
    profile = DeviceProfile(
        model=_known("Pixel 8"),
        device_codename=_known("shiba"),
        oem_unlock_setting=_known("1"),
        bootloader_state=_known("locked"),
    )
    report = assess_device(profile)
    assert any("does not prove" in c.lower() for c in report.contradictions)


def test_s10e_profile_official_support_requires_evidence() -> None:
    profile = DeviceProfile(
        model=_known("SM-G970F"),
        device_codename=_known("beyond0lte"),
    )
    # Profile alone (no evidence) -> investigation required, not auto-supported.
    report = assess_device(profile)
    assert report.classification is FeasibilityClassification.DEVICE_SPECIFIC_INVESTIGATION_REQUIRED

    evidence = [
        ResearchRecord(
            manufacturer="Samsung",
            exact_model="SM-G970F",
            product_codename="beyond0lte",
            source_url="https://example.com/oem-policy",
            evidence_excerpt="Samsung documents Exynos bootloader unlock via OEM setting.",
            evidence_classification=EvidenceClassification.OFFICIAL_OEM_POLICY,
            confidence=Confidence.VERIFIED,
            independent_corroboration=True,
        )
    ]
    report2 = assess_device(profile, evidence)
    assert report2.classification is FeasibilityClassification.OFFICIAL_UNLOCK_SUPPORTED


def test_mismatched_evidence_model_is_contradiction() -> None:
    profile = DeviceProfile(
        model=_known("SM-G970F"),
        device_codename=_known("beyond0lte"),
    )
    evidence = [
        ResearchRecord(
            manufacturer="Samsung",
            exact_model="SM-G991B",
            product_codename="beyond0lte",
            source_url="https://example.com/other-model",
            evidence_excerpt="Unlock requires xyz.",
            confidence=Confidence.REPORTED,
        )
    ]
    report = assess_device(profile, evidence)
    assert any("does not match device model" in c for c in report.contradictions)


def test_unrelated_official_evidence_does_not_prove_unlock_support() -> None:
    profile = DeviceProfile(model=_known("SM-G970F"), device_codename=_known("beyond0lte"))
    evidence = [ResearchRecord(
        manufacturer="Samsung", exact_model="SM-G991B", product_codename="beyond0lte",
        source_url="https://example.com", evidence_excerpt="Another model",
        evidence_classification=EvidenceClassification.OFFICIAL_OEM_POLICY,
        independent_corroboration=True,
    )]
    assert assess_device(profile, evidence).classification is FeasibilityClassification.DEVICE_SPECIFIC_INVESTIGATION_REQUIRED


def test_unrecognized_bootloader_property_is_not_unlocked(monkeypatch) -> None:
    from mordecai.unlock_intel import device_profile

    monkeypatch.setattr(device_profile, "_getprop", lambda _: "unknown")
    monkeypatch.setattr(device_profile, "_fastboot_getvar", lambda _: None)
    assert device_profile._bootloader_state().value is None


def test_device_profiler_does_not_substitute_unrelated_properties(monkeypatch) -> None:
    from mordecai.unlock_intel import device_profile

    props = {
        "ro.soc.manufacturer": "Vendor",
        "ro.product.first_api_level": "28",
        "ro.build.characteristics": "phone",
    }
    monkeypatch.setattr(device_profile, "_getprop", props.get)
    monkeypatch.setattr(device_profile, "_get_setting", lambda *_: None)
    monkeypatch.setattr(device_profile, "_run_command", lambda *args, **kwargs: None)
    monkeypatch.setattr(device_profile.shutil, "which", lambda _: None)
    profile = device_profile.DeviceProfiler().collect()
    assert profile.soc.value is None
    assert profile.api_level.value is None
    assert profile.hardware_revision.value is None


def test_capability_profile_lookup() -> None:
    assert profile_for_codename("beyond0lte") is GALAXY_S10E_PROFILE
    assert profile_for_codename("BEYOND0LTE") is GALAXY_S10E_PROFILE
    assert profile_for_codename("nonexistent") is None
    assert profile_for_codename(None) is None


def test_exact_samsung_firmware_reference_is_read_only() -> None:
    from mordecai.unlock_intel.samsung_firmware import (
        firmware_reference_for,
        parse_samsung_fingerprint,
    )

    tab = firmware_reference_for("SM-X520", "X520XXSBCZI2")
    assert tab is not None
    assert tab.android_version == "16"
    assert tab.bootloader_locked is True

    a50s = firmware_reference_for("SM-A507FN", "A507FNXXS7DWD1")
    assert a50s is not None
    assert a50s.android_version == "11"
    assert a50s.kernel_release == "4.14.113-24260844"

    parsed = parse_samsung_fingerprint("SM-G990B", incremental_build="G990BXXSLIZH2")
    assert parsed["status"] == "matched_exact_build"
    assert parsed["exploit_payload_integration"] is False
    assert parsed["modifying_operation_allowed"] is False


def test_upstream_privileged_surface_references_are_read_only() -> None:
    from mordecai.unlock_intel.samsung_firmware import privileged_surface_reference_for

    dex = privileged_surface_reference_for("bjendaik/DexAdvanced")
    assert dex is not None
    assert "uid=2000" in dex.uid_mode
    assert "uid=0" in dex.uid_mode
    assert "arbitrary UID 0 shell" in dex.excluded_operations

    dirty = privileged_surface_reference_for("combeng6th/DirtyInit")
    assert dirty is not None
    assert "DirtyFrag/DirtyInit payload" in dirty.excluded_operations

    a50s = privileged_surface_reference_for("GanishaMGN/a50s-root")
    assert a50s is not None
    assert a50s.license_status.startswith("MIT")
    assert "Odin firmware/boot/recovery flashing" in a50s.excluded_operations


def test_unknown_samsung_firmware_is_not_inferred() -> None:
    from mordecai.unlock_intel.samsung_firmware import parse_samsung_fingerprint

    parsed = parse_samsung_fingerprint("SM-G991B", incremental_build="UNKNOWNBUILD")
    assert parsed["status"] == "unknown_or_not_cataloged"
    assert parsed["reference"] is None


def test_root_access_inventory_is_complete_and_non_mutating() -> None:
    from mordecai.unlock_intel.research import inventory_root_access_options

    profile = DeviceProfile(
        model=_known("SM-G970F"),
        device_codename=_known("beyond0lte"),
        bootloader_state=_known("locked", "getprop:test"),
        oem_unlock_setting=_known("1", "settings:test"),
        root_status=_known("not_detected", "su_path_scan"),
        magisk_status=_known("not_detected", "magisk_path_scan"),
    )
    inventory = inventory_root_access_options(profile)
    ids = {option.id for option in inventory.options}

    assert {"shizuku-wireless-adb", "official-oem-unlock", "vendor-recovery-fastboot", "public-vulnerability-research"} <= ids
    assert inventory.no_root_required is True
    assert inventory.confirmation_required is True
    assert all(option.mutation_allowed is False for option in inventory.options)


def test_existing_root_is_reported_without_automatic_privilege() -> None:
    from mordecai.unlock_intel.research import inventory_root_access_options

    inventory = inventory_root_access_options(DeviceProfile(root_status=_known("uid0_verified", "id:-u")))
    assert inventory.already_rooted is True
    assert any(option.id == "existing-root" for option in inventory.options)


def test_unverified_root_indicators_do_not_claim_working_root_or_magisk() -> None:
    from mordecai.unlock_intel.research import inventory_root_access_options

    profile = DeviceProfile(
        root_status=_known("su_binary_present"),
        magisk_status=_known("root_present_magisk_not_confirmed"),
    )
    inventory = inventory_root_access_options(profile)
    assert inventory.already_rooted is False
    assert not any(option.id in {"existing-root", "magisk-management"} for option in inventory.options)


def test_device_profile_supports_security_recovery_and_regional_fields() -> None:
    profile = DeviceProfile(
        selinux_status=_known("enforcing", "getenforce"),
        regional_variant=_known("SIM-free", "getprop:test"),
        recovery_available=_known("stock-recovery-detected", "recovery:path"),
        usb_debugging=_known("1", "settings:get:global.adb_enabled"),
        adb_authorization=_known("authorized", "adb:test"),
        available_storage=_known("4096 MB", "df:test"),
        battery_condition=_known("charging 75%", "dumpsys:battery"),
        installed_components=_known("package:com.example.app", "pm:list-packages:-e"),
        kernel_config_available=_known("available", "filesystem:/proc/config.gz"),
    )
    summary = profile.summary()
    assert summary["regional_variant"] == "SIM-free"
    assert summary["recovery_available"] == "stock-recovery-detected"


def test_report_disclaimer_present() -> None:
    report = UnlockResearcher().assess(DeviceProfile())
    assert "Research only" in report.disclaimer


def test_dipe_report_integrates_profile_assessment_and_read_only_apk_analysis() -> None:
    from mordecai.unlock_intel.dipe import DeviceIntelligenceEngine

    profile = DeviceProfile(
        model=_known("SM-G970F"),
        device_codename=_known("beyond0lte"),
        build_fingerprint=_known("samsung/beyond0lte/beyond0:10/TEST:user/release-keys"),
    )
    apk_analysis = {
        "status": "measured",
        "manifest_present": True,
        "counts": {"smali_files": 1, "native_files": 0, "resource_files": 2},
    }

    report = DeviceIntelligenceEngine().build(profile, [], apk_analysis)

    assert report.contract == "mordecai-dipe/v1"
    assert report.capability_profile["codename"] == "beyond0lte"
    assert report.apk_analysis["status"] == "measured"
    assert any("advisory" in step.lower() for step in report.engineering_plan)
    assert report.mutation_performed is False
    assert "No exploit" in report.disclaimer
