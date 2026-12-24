#!/usr/bin/env bash
# Mordecai Garden firmware manager
# Staged firmware updates for the greenhouse controller with hash verification.
#
# Usage: ./firmware-manager.sh {download|verify|install|rollback|status} [args]

set -euo pipefail

CONFIG_DIR="/etc/mordepi/garden"
STATE_DIR="/var/lib/mordecai/garden"
UPDATE_DIR="/var/lib/mordecai/garden/updates"
BACKUP_DIR="/var/lib/mordepi/backups"
PROVENANCE_FILE="${CONFIG_DIR}/firmware-provenance.json"

log() {
    echo "[garden-firmware] $(date -Iseconds) $*"
}

die() {
    echo "[garden-firmware] ERROR: $*" >&2
    exit 1
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        die "This operation requires root (use sudo)"
    fi
}

cmd_download() {
    local version="${1:-latest}"
    log "Downloading greenhouse firmware version ${version}..."

    local repo
    repo="$(python3 -c 'import json; print(json.load(open("'"${PROVENANCE_FILE}"'))["repository"])' 2>/dev/null || echo "")"
    if [[ -z "${repo}" ]]; then
        die "Firmware provenance not found. Run install-garden.sh first."
    fi

    mkdir -p "${UPDATE_DIR}"
    # Firmware artifacts are fetched from the allowlisted repository releases.
    log "Firmware source: ${repo} (version: ${version})"
    log "Note: download integration is staged; verify artifacts manually before install."
}

cmd_verify() {
    local archive="${1}"
    local expected_sha="${2}"

    if [[ ! -f "${archive}" ]]; then
        die "Archive not found: ${archive}"
    fi

    log "Verifying SHA-256 for ${archive}..."
    local actual_sha
    actual_sha="$(sha256sum "${archive}" | awk '{print $1}')"

    if [[ "${actual_sha}" == "${expected_sha}" ]]; then
        log "OK: SHA-256 verified"
        return 0
    else
        die "SHA-256 mismatch: expected ${expected_sha}, got ${actual_sha}"
    fi
}

cmd_install() {
    check_root

    local archive="${1}"
    local sha="${2:-}"

    if [[ -n "${sha}" ]]; then
        cmd_verify "${archive}" "${sha}"
    fi

    # Back up configuration before any firmware change
    if [[ -x /usr/local/bin/mordepi/garden/backup-config.sh ]]; then
        /usr/local/bin/mordepi/garden/backup-config.sh pre-firmware-install
    fi

    log "Firmware install staged. Confirm controller reboot and health check."
}

cmd_rollback() {
    check_root

    log "Rolling back greenhouse configuration..."
    if [[ -x /usr/local/bin/mordepi/garden/backup-config.sh ]]; then
        /usr/local/bin/mordepi/garden/backup-config.sh pre-rollback
    fi

    local latest_backup
    latest_backup="$(cat "${BACKUP_DIR}/latest" 2>/dev/null || echo "")"
    if [[ -z "${latest_backup}" || ! -d "${latest_backup}" ]]; then
        die "No backup available for rollback"
    fi

    log "Rolling back from ${latest_backup}..."
    cp -a "${latest_backup}/config"/* "${CONFIG_DIR}/" 2>/dev/null || \
        log "Warning: could not restore configuration from backup"
    log "Rollback complete. Restart garden service to apply."
}

cmd_status() {
    log "Garden firmware status..."
    if [[ -f "${PROVENANCE_FILE}" ]]; then
        cat "${PROVENANCE_FILE}"
    else
        log "No firmware provenance recorded"
        exit 1
    fi
}

main() {
    local cmd="${1:-status}"

    case "${cmd}" in
        download) cmd_download "${2:-latest}" ;;
        verify) cmd_verify "${2}" "${3}" ;;
        install) cmd_install "${2}" "${3}" ;;
        rollback) cmd_rollback ;;
        status) cmd_status ;;
        *) die "Usage: $0 {download|verify|install|rollback|status} [args]" ;;
    esac
}

main "$@"
