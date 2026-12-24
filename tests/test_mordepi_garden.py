import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GARDEN = ROOT / "mordepi"


def test_garden_mode_contains_required_configuration_and_services():
    mode = GARDEN / "modes" / "garden"
    assert (mode / "README.md").is_file()
    assert (mode / "defaults.env").is_file()
    assert (mode / "garden-config.yaml").is_file()
    assert (mode / "systemd" / "mordecai-garden.service").is_file()
    assert (mode / "systemd" / "mordecai-plugin-bridge.service").is_file()


def test_garden_mode_is_in_build_and_parity_contracts():
    build = (GARDEN / "build-image" / "build-image.sh").read_text()
    parity = (GARDEN / "parity_check.sh").read_text()
    assert "garden" in build
    assert "garden" in parity
    assert "setup_garden_mode" in build


def test_garden_firmware_provenance_is_pinned_to_source_repository():
    defaults = (GARDEN / "modes" / "garden" / "defaults.env").read_text()
    config = (GARDEN / "modes" / "garden" / "garden-config.yaml").read_text()
    source = "https://github.com/smokydastona/Solar-LORA-Greenhouse-Automation.git"
    assert source in defaults
    assert source in config


def test_garden_control_center_is_read_only():
    source = (GARDEN / "garden" / "garden_control_center.py").read_text()
    assert "does NOT modify actuator state" in source
    assert 'path == "/api/garden/state"' in source
    assert 'path == "/api/garden/summary"' in source
