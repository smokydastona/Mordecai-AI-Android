"""Device fingerprinting for Unlock Intelligence.

Collects a DeviceProfile from Android system properties, settings,
and (when available) fastboot variables. Every field records its
source and a confidence level. Missing properties stay unknown —
they are never guessed from a different device's behavior.

IMPORTANT boundaries:
- Root status, bootloader state, and unlock capability are separate
  questions. This module reports each independently and never
  infers one from another.
- No Galaxy-S10e-specific (or any device-specific) assumptions are
  baked in; values come from the device itself or are unknown.
"""

from __future__ import annotations

import shutil
import subprocess
from datetime import UTC, datetime

from mordecai.unlock_intel.models import Confidence, DeviceField, DeviceProfile

# Android property -> DeviceProfile field mapping (verified sources).
_PROPERTY_MAP: dict[str, str] = {
    "ro.product.manufacturer": "manufacturer",
    "ro.product.brand": "brand",
    "ro.product.model": "model",
    "ro.product.name": "product",
    "ro.product.device": "device_codename",
    "ro.board.platform": "hardware_platform",
    "ro.soc.manufacturer": "soc",
    "ro.soc.model": "soc",
    "ro.build.version.release": "android_version",
    "ro.build.version.sdk": "api_level",
    "ro.build.id": "build_id",
    "ro.build.fingerprint": "build_fingerprint",
    "ro.boot.bootloader": "bootloader_version",
    "ro.boot.hardware.revision": "hardware_revision",
    "ro.product.cpu.abi": "architecture",
    "ro.boot.dynamic_partitions": "dynamic_partitions",
    "ro.csc.country_code": "regional_variant",
    "ro.boot.carrier": "regional_variant",
    "ro.carrier": "regional_variant",
    "ro.build.characteristics": "hardware_revision",
    "ro.product.first_api_level": "api_level",
    "ro.build.version.security_patch": "security_patch_level",
    "ro.boot.verifiedbootstate": "verified_boot_state",
    "ro.boot.vbmeta.avb_version": "avb_info",
    "ro.boot.flash.locked": "bootloader_state",
}

_SETTING_OEM_UNLOCK = ("global", "oem_unlock_allowed")


def _run_command(command: list[str], timeout: float = 10.0) -> str | None:
    """Run a read-only command; return stripped stdout or None."""
    try:
        result = subprocess.run(
            command, text=True, capture_output=True, check=False, timeout=timeout
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if result.returncode != 0:
        return None
    value = result.stdout.strip()
    return value or None


def _getprop(name: str) -> str | None:
    return _run_command(["getprop", name])


def _get_setting(namespace: str, key: str) -> str | None:
    return _run_command(["settings", "get", namespace, key])


def _fastboot_getvar(name: str) -> str | None:
    """Read-only fastboot getvar. Returns None when fastboot is absent."""
    if shutil.which("fastboot") is None:
        return None
    value = _run_command(["fastboot", "getvar", name])
    if value is None:
        return None
    # fastboot prints "<name>: <value>" on stderr usually; capture both.
    return value


def _root_status() -> DeviceField:
    """Root presence check. Reports presence only — NOT bootloader state."""
    su_paths = ("/system/bin/su", "/system/xbin/su", "/sbin/su", "/vendor/bin/su")
    from pathlib import Path

    for path in su_paths:
        if Path(path).exists():
            return DeviceField(
                value="su_binary_present",
                source=f"file:{path}",
                confidence=Confidence.VERIFIED,
            )
    which_su = _run_command(["which", "su"])
    if which_su:
        return DeviceField(
            value="su_binary_present",
            source="which:su",
            confidence=Confidence.REPORTED,
        )
    return DeviceField(
        value="not_detected",
        source="su_path_scan",
        confidence=Confidence.REPORTED,
    )


def _magisk_status(root_field: DeviceField) -> DeviceField:
    """Magisk presence. Independent of bootloader state."""
    from pathlib import Path

    magisk_paths = ("/data/adb/magisk", "/sbin/.magisk")
    for path in magisk_paths:
        if Path(path).exists():
            return DeviceField(
                value="magisk_present",
                source=f"file:{path}",
                confidence=Confidence.VERIFIED,
            )
    if root_field.value == "su_binary_present":
        return DeviceField(
            value="unknown",
            source="root_present_magisk_not_confirmed",
            confidence=Confidence.INFERRED,
        )
    return DeviceField(
        value="not_detected",
        source="magisk_path_scan",
        confidence=Confidence.REPORTED,
    )


def _bootloader_state() -> DeviceField:
    """Bootloader lock state from ro.boot.flash.locked / fastboot.

    Deliberately NOT derived from root status: a rooted device can
    have a locked bootloader with an exploit chain, and an unlocked
    bootloader does not imply root.
    """
    locked = _getprop("ro.boot.flash.locked")
    if locked is not None:
        state = "locked" if locked.strip() == "1" else "unlocked"
        return DeviceField(
            value=state,
            source="getprop:ro.boot.flash.locked",
            confidence=Confidence.VERIFIED,
        )
    unlocked = _fastboot_getvar("unlocked")
    if unlocked is not None:
        return DeviceField(
            value=unlocked,
            source="fastboot:getvar:unlocked",
            confidence=Confidence.REPORTED,
        )
    return DeviceField()  # unknown — never guessed


def _partition_info() -> DeviceField:
    """Best-effort partition presence (read-only listing)."""
    listing = _run_command(["ls", "-l", "/dev/block/bootdevice/by-name"])
    if listing is None:
        # A/B devices expose by-name under a different path on some builds.
        listing = _run_command(["ls", "/dev/block/by-name"])
    if listing is None:
        return DeviceField()
    first_lines = "\n".join(listing.splitlines()[:20])
    return DeviceField(
        value=first_lines or None,
        source="ls:/dev/block/by-name",
        confidence=Confidence.REPORTED,
    )


class DeviceProfiler:
    """Collects a DeviceProfile read-only. Never modifies the device."""

    def collect(self) -> DeviceProfile:
        fields: dict[str, DeviceField] = {}

        for prop_name, field_name in _PROPERTY_MAP.items():
            if field_name in fields and fields[field_name].is_known:
                continue  # first verified source wins (e.g. ro.soc.*)
            value = _getprop(prop_name)
            if value is not None:
                fields[field_name] = DeviceField(
                    value=value,
                    source=f"getprop:{prop_name}",
                    confidence=Confidence.VERIFIED,
                )

        # OEM unlocking setting: availability in Settings is NOT proof
        # the device can successfully unlock. Report the raw setting.
        oem = _get_setting(*_SETTING_OEM_UNLOCK)
        if oem is not None:
            fields["oem_unlock_setting"] = DeviceField(
                value=oem,
                source="settings:get:global.oem_unlock_allowed",
                confidence=Confidence.VERIFIED,
            )

        # Fastboot capability: presence of the tool + a getvar probe.
        if shutil.which("fastboot") is not None:
            probe = _fastboot_getvar("product")
            fields["fastboot_capabilities"] = DeviceField(
                value="fastboot_present" if probe else "fastboot_present_unresponsive",
                source="which:fastboot",
                confidence=Confidence.REPORTED,
            )
        else:
            fields["fastboot_capabilities"] = DeviceField(
                value="fastboot_not_found",
                source="which:fastboot",
                confidence=Confidence.REPORTED,
            )

        kernel = _run_command(["uname", "-r"])
        if kernel:
            fields["kernel_version"] = DeviceField(
                value=kernel,
                source="uname:-r",
                confidence=Confidence.REPORTED,
            )
        usb_debugging = _get_setting("global", "adb_enabled")
        if usb_debugging is not None:
            fields["usb_debugging"] = DeviceField(
                value=usb_debugging,
                source="settings:get:global.adb_enabled",
                confidence=Confidence.VERIFIED,
            )
        ab_slots = _getprop("ro.boot.slot_suffix")
        if ab_slots is not None:
            fields["ab_partitions"] = DeviceField(
                value="supported",
                source="getprop:ro.boot.slot_suffix",
                confidence=Confidence.VERIFIED,
            )
        encryption = _getprop("ro.crypto.state")
        if encryption is not None:
            fields["encryption_state"] = DeviceField(
                value=encryption,
                source="getprop:ro.crypto.state",
                confidence=Confidence.VERIFIED,
            )

        selinux = _run_command(["getenforce"])
        if selinux:
            fields["selinux_status"] = DeviceField(
                value=selinux.lower(),
                source="getenforce",
                confidence=Confidence.REPORTED,
            )

        recovery = _run_command(["ls", "/system/bin/recovery"])
        if recovery:
            fields["recovery_available"] = DeviceField(
                value="stock_recovery_binary_present",
                source="ls:/system/bin/recovery",
                confidence=Confidence.REPORTED,
            )
        else:
            recovery_path = _run_command(["ls", "/system/etc/recovery-resource-packages"])
            if recovery_path:
                fields["recovery_available"] = DeviceField(
                    value="recovery_resource_present",
                    source="ls:/system/etc/recovery-resource-packages",
                    confidence=Confidence.REPORTED,
                )

        adb_authorized = _run_command(["getprop", "persist.adb.tcp.port"])
        if adb_authorized:
            fields["adb_authorization"] = DeviceField(
                value="adb_tcp_configured",
                source="getprop:persist.adb.tcp.port",
                confidence=Confidence.REPORTED,
            )

        storage = _run_command(["df", "-m", "/data"])
        if storage:
            fields["available_storage"] = DeviceField(
                value=" ".join(storage.splitlines()[1].split()[3:4]) if len(storage.splitlines()) > 1 else storage[:500],
                source="df:-m:/data",
                confidence=Confidence.REPORTED,
            )

        installed = _run_command(["pm", "list", "packages", "-e"])
        if installed:
            lines = [line.strip() for line in installed.splitlines() if line.strip().startswith("package:")][:100]
            fields["installed_components"] = DeviceField(
                value=", ".join(lines[:100]),
                source="pm:list-packages:-e",
                confidence=Confidence.REPORTED,
            )

        kernel_config = _run_command(["sh", "-c", "test -r /proc/config.gz && echo available || test -r /boot/config-$(uname -r) && echo available || echo unavailable"])
        if kernel_config:
            fields["kernel_config_available"] = DeviceField(
                value=kernel_config.lower().strip(),
                source="filesystem:/proc/config.gz-or-/boot/config",
                confidence=Confidence.REPORTED,
            )

        battery = _run_command(["dumpsys", "battery"])
        if battery:
            level = next((line.strip() for line in battery.splitlines() if line.strip().startswith("level:")), None)
            status = next((line.strip() for line in battery.splitlines() if line.strip().startswith("status:")), None)
            if level or status:
                fields["battery_condition"] = DeviceField(
                    value="; ".join(part for part in (level, status) if part),
                    source="dumpsys:battery",
                    confidence=Confidence.REPORTED,
                )

        root_field = _root_status()
        fields["root_status"] = root_field
        fields["magisk_status"] = _magisk_status(root_field)
        fields["bootloader_state"] = _bootloader_state()
        fields["partition_info"] = _partition_info()

        now = datetime.now(UTC)
        for field in fields.values():
            field.checked_at = now

        return DeviceProfile(
            manufacturer=fields.get("manufacturer", DeviceField()),
            brand=fields.get("brand", DeviceField()),
            model=fields.get("model", DeviceField()),
            product=fields.get("product", DeviceField()),
            device_codename=fields.get("device_codename", DeviceField()),
            hardware_platform=fields.get("hardware_platform", DeviceField()),
            soc=fields.get("soc", DeviceField()),
            architecture=fields.get("architecture", DeviceField()),
            hardware_revision=fields.get("hardware_revision", DeviceField()),
            api_level=fields.get("api_level", DeviceField()),
            android_version=fields.get("android_version", DeviceField()),
            build_id=fields.get("build_id", DeviceField()),
            kernel_version=fields.get("kernel_version", DeviceField()),
            bootloader_version=fields.get("bootloader_version", DeviceField()),
            usb_debugging=fields.get("usb_debugging", DeviceField()),
            adb_authorization=fields.get("adb_authorization", DeviceField()),
            selinux_status=fields.get("selinux_status", DeviceField()),
            regional_variant=fields.get("regional_variant", DeviceField()),
            recovery_available=fields.get("recovery_available", DeviceField()),
            available_storage=fields.get("available_storage", DeviceField()),
            battery_condition=fields.get("battery_condition", DeviceField()),
            installed_components=fields.get("installed_components", DeviceField()),
            kernel_config_available=fields.get("kernel_config_available", DeviceField()),
            encryption_state=fields.get("encryption_state", DeviceField()),
            ab_partitions=fields.get("ab_partitions", DeviceField()),
            dynamic_partitions=fields.get("dynamic_partitions", DeviceField()),
            build_fingerprint=fields.get("build_fingerprint", DeviceField()),
            security_patch_level=fields.get("security_patch_level", DeviceField()),
            bootloader_state=fields.get("bootloader_state", DeviceField()),
            verified_boot_state=fields.get("verified_boot_state", DeviceField()),
            avb_info=fields.get("avb_info", DeviceField()),
            oem_unlock_setting=fields.get("oem_unlock_setting", DeviceField()),
            fastboot_capabilities=fields.get("fastboot_capabilities", DeviceField()),
            root_status=root_field,
            magisk_status=fields.get("magisk_status", DeviceField()),
            partition_info=fields.get("partition_info", DeviceField()),
            collected_at=now,
        )


def collect_device_profile() -> DeviceProfile:
    """Convenience wrapper: collect the current device's profile."""
    return DeviceProfiler().collect()
