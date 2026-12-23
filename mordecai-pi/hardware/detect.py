#!/usr/bin/env python3
"""Mordecai OS — Raspberry Pi Edition hardware detection.

Detects available Raspberry Pi hardware and configures the system accordingly.
Supports Pi 5, Pi 4, Pi 3, and future hardware through a maintainable compatibility layer.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

PI_MODEL_FILE = "/proc/device-tree/model"
PI_REVISION_FILE = "/proc/device-tree/system/linux,revision"
MEMORY_INFO_FILE = "/proc/meminfo"
COMPAT_FILE = "/etc/mordecai-pi/hardware/compatibility.yaml"


def read_model() -> str:
    """Read Raspberry Pi model from device tree."""
    try:
        model = Path(PI_MODEL_FILE).read_text(encoding="utf-8", errors="replace").strip("\x00")
        return model
    except (OSError, FileNotFoundError):
        return "unknown"


def read_revision() -> str:
    """Read Raspberry Pi revision code."""
    try:
        rev = Path(PI_REVISION_FILE).read_bytes().hex()
        return rev
    except (OSError, FileNotFoundError):
        return ""


def read_memory_kb() -> int:
    """Read total memory in KB from /proc/meminfo."""
    try:
        meminfo = Path(MEMORY_INFO_FILE).read_text(encoding="utf-8")
        match = re.search(r"MemTotal:\s+(\d+)\s+kB", meminfo)
        if match:
            return int(match.group(1))
    except (OSError, FileNotFoundError):
        pass
    return 0


def detect_pi_model(model: str) -> dict[str, str | int]:
    """Classify the detected Pi model and return hardware profile."""
    model_lower = model.lower()

    if "raspberry pi 5" in model_lower:
        return {
            "model": "pi5",
            "family": "pi5",
            "ram_gb": 4 if read_memory_kb() < 8_000_000 else 8,
            "cpu_cores": 4,
            "arch": "arm64",
            "status": "primary",
            "recommended_modes": [
                "desktop",
                "headless",
                "ai-server",
                "hive-coordinator",
                "development",
                "home-assistant",
            ],
        }

    if "raspberry pi 4" in model_lower:
        return {
            "model": "pi4",
            "family": "pi4",
            "ram_gb": 4 if read_memory_kb() < 8_000_000 else 8,
            "cpu_cores": 4,
            "arch": "arm64",
            "status": "primary",
            "recommended_modes": [
                "desktop",
                "headless",
                "ai-server",
                "hive-coordinator",
                "development",
                "home-assistant",
            ],
        }

    if "raspberry pi 3" in model_lower:
        return {
            "model": "pi3",
            "family": "pi3",
            "ram_gb": 1 if read_memory_kb() < 2_000_000 else 2,
            "cpu_cores": 4,
            "arch": "arm64",
            "status": "best-effort",
            "recommended_modes": ["headless", "ai-server", "home-assistant"],
        }

    # Future hardware compatibility layer
    return {
        "model": "unknown",
        "family": "future",
        "ram_gb": max(1, read_memory_kb() // 1_000_000),
        "cpu_cores": 4,
        "arch": "arm64",
        "status": "untested",
        "recommended_modes": ["headless"],
    }


def write_hardware_profile(profile: dict) -> None:
    """Write detected hardware profile to /etc/mordecai-pi/hardware/."""
    profile_dir = Path("/etc/mordecai-pi/hardware")
    profile_dir.mkdir(parents=True, exist_ok=True)

    profile_path = profile_dir / "detected.json"
    profile_path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")

    # Also write a simple mode recommendation
    mode_path = profile_dir / "recommended-mode"
    modes = profile.get("recommended_modes", ["headless"])
    mode_path.write_text(modes[0] + "\n", encoding="utf-8")


def configure_for_hardware(profile: dict) -> None:
    """Apply hardware-specific configuration."""
    ram_gb = profile.get("ram_gb", 1)

    # Adjust Mordecai settings based on available RAM
    config_dir = Path("/etc/mordecai-pi")
    config_dir.mkdir(parents=True, exist_ok=True)

    mordecai_conf = config_dir / "hardware.conf"
    lines = [
        f"MORDECAI_PI_MODEL={profile.get('model', 'unknown')}",
        f"MORDECAI_PI_RAM_GB={ram_gb}",
        f"MORDECAI_PI_CPU_CORES={profile.get('cpu_cores', 4)}",
        f"MORDECAI_PI_STATUS={profile.get('status', 'unknown')}",
        f"MORDECAI_PI_ARCH={profile.get('arch', 'arm64')}",
    ]

    # AI model configuration based on RAM
    if ram_gb >= 8:
        lines.append("MORDECAI_AI_MODEL_SIZE=large")
        lines.append("MORDECAI_LOCAL_MODELS=enabled")
    elif ram_gb >= 4:
        lines.append("MORDECAI_AI_MODEL_SIZE=medium")
        lines.append("MORDECAI_LOCAL_MODELS=enabled")
    else:
        lines.append("MORDECAI_AI_MODEL_SIZE=small")
        lines.append("MORDECAI_LOCAL_MODELS=limited")

    mordecai_conf.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    model = read_model()
    profile = detect_pi_model(model)

    print(f"Detected hardware: {model}")
    print(f"Profile: {profile['model']} ({profile['family']})")
    print(f"RAM: {profile['ram_gb']} GB")
    print(f"Status: {profile['status']}")
    print(f"Recommended modes: {', '.join(profile['recommended_modes'])}")

    write_hardware_profile(profile)
    configure_for_hardware(profile)

    print("Hardware profile written to /etc/mordecai-pi/hardware/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
