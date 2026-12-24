#!/usr/bin/env bash
# Mordecai Garden Mode installation script
# Installs the greenhouse integration package on Mordecai OS.
#
# Usage: sudo ./install-garden.sh [version]
#   version: target version (e.g. v1.2.3) or "latest"

set -euo pipefail

MORDECAI_PI_DIR="/opt/mordecai"
GARDEN_DIR="${MORDECAI_PI_DIR}/garden"
CONFIG_DIR="/etc/mordepi/garden"
STATE_DIR="/var/lib/mordecai/garden"
LOG_DIR="/var/log/mordecai"
BACKUP_DIR="/var/lib/mordepi/backups"
FIRMWARE_REPO="https://github.com/smokydastona/Solar-LORA-Greenhouse-Automation.git"
FIRMWARE_BRANCH="main"

log() {
    echo "[install-garden] $*"
}

die() {
    echo "[install-garden] ERROR: $*" >&2
    exit 1
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        die "This script must be run as root (use sudo)"
    fi
}

install_dependencies() {
    log "Installing garden integration dependencies..."
    local deps=(python3 python3-pip curl sha256sum mosquitto-clients)
    local missing=()
    for dep in "${deps[@]}"; do
        if ! command -v "${dep}" &>/dev/null; then
            missing+=("${dep}")
        fi
    done
    if (( ${#missing[@]} > 0 )); then
        log "Installing missing packages: ${missing[*]}"
        apt-get update -qq
        apt-get install -y --no-install-recommends "${missing[@]}"
    fi
}

create_directories() {
    log "Creating garden directories..."
    mkdir -p "${GARDEN_DIR}"
    mkdir -p "${CONFIG_DIR}"
    mkdir -p "${STATE_DIR}"
    mkdir -p "${LOG_DIR}"
    mkdir -p "${BACKUP_DIR}"
    mkdir -p /usr/local/bin/mordepi/garden
}

install_defaults() {
    log "Installing garden defaults and configuration..."

    # Install defaults.env if not present
    if [[ ! -f "${CONFIG_DIR}/defaults.env" ]]; then
        cp "${MORDECAI_PI_DIR}/garden/defaults.env" "${CONFIG_DIR}/defaults.env"
        chmod 640 "${CONFIG_DIR}/defaults.env"
    fi

    # Install garden-config.yaml if not present
    if [[ ! -f "${CONFIG_DIR}/garden-config.yaml" ]]; then
        cp "${MORDECAI_PI_DIR}/garden/garden-config.yaml" "${CONFIG_DIR}/garden-config.yaml"
        chmod 640 "${CONFIG_DIR}/garden-config.yaml"
    fi
}

pin_firmware_provenance() {
    log "Pinning greenhouse firmware provenance..."

    local provenance_file="${CONFIG_DIR}/firmware-provenance.json"
    local revision=""
    if git ls-remote "${FIRMWARE_REPO}" "${FIRMWARE_BRANCH}" >/dev/null 2>&1; then
        revision="$(git ls-remote "${FIRMWARE_REPO}" "${FIRMWARE_BRANCH}" | awk '{print $1}')"
    fi

    cat > "${provenance_file}" << EOF
{
  "repository": "${FIRMWARE_REPO}",
  "branch": "${FIRMWARE_BRANCH}",
  "commit": "${revision}",
  "installed_at": "$(date -Iseconds)",
  "package": "mordecai-garden",
  "integration_layer_only": true,
  "note": "C++ firmware source is not bundled. This records provenance only."
}
EOF

    chmod 640 "${provenance_file}"
    log "Firmware provenance recorded at ${provenance_file}"
}

install_systemd_units() {
    log "Installing garden systemd units..."
    local unit_dir="/etc/systemd/system"
    mkdir -p "${unit_dir}"

    for unit in \
        mordecai-garden.service \
        mordecai-garden-health.service \
        mordecai-garden-health.timer \
        mordecai-garden-maintenance.service \
        mordecai-garden-maintenance.timer \
        mordecai-garden-backup.service \
        mordecai-garden-backup.timer \
        mordecai-plugin-bridge.service; do

        if [[ -f "${MORDECAI_PI_DIR}/garden/systemd/${unit}" ]]; then
            cp "${MORDECAI_PI_DIR}/garden/systemd/${unit}" "${unit_dir}/${unit}"
            chmod 644 "${unit_dir}/${unit}"
        fi
    done

    systemctl daemon-reload 2>/dev/null || true
}

configure_ownership() {
    log "Configuring ownership..."
    chown -R mordecai:mordecai \
        "${STATE_DIR}" "${LOG_DIR}" "${CONFIG_DIR}" "${BACKUP_DIR}" \
        2>/dev/null || true
}

main() {
    local target_version="${1:-latest}"
    log "Installing Mordecai Garden Mode (target: ${target_version})..."

    check_root
    install_dependencies
    create_directories
    install_defaults
    pin_firmware_provenance
    install_systemd_units
    configure_ownership

    log "Garden Mode installation complete."
    log "Next steps:"
    log "  1. Edit /etc/mordepi/garden/defaults.env with your controller URL"
    log "  2. Enable systemd services: systemctl enable --now mordecai-garden.service"
    log "  3. Verify health: /usr/local/bin/mordepi/garden/health-check.sh"
}

main "$@"
