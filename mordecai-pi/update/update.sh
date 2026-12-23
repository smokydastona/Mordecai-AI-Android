#!/usr/bin/env bash
# Mordecai OS — Raspberry Pi Edition in-place update system
# Updates Mordecai to the latest version without destroying user data.
#
# Usage: ./update.sh [version]
#   version: target version (e.g. v1.2.3) or "latest"

set -euo pipefail

MORDECAI_PI_DIR="/opt/mordecai-pi"
BACKUP_DIR="/var/lib/mordecai-pi/backups"
UPDATE_DIR="/var/lib/mordecai-pi/updates"
CURRENT_VERSION_FILE="/etc/mordecai-pi/mode.conf"

log() {
    echo "[update] $*"
}

die() {
    echo "[update] ERROR: $*" >&2
    exit 1
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        die "This script must be run as root (use sudo)"
    fi
}

get_current_version() {
    grep "MORDECAI_VERSION" "${CURRENT_VERSION_FILE}" 2>/dev/null | cut -d= -f2 || echo "unknown"
}

backup_user_data() {
    log "Backing up user data before update..."

    local timestamp
    timestamp="$(date +%Y%m%d-%H%M%S)"
    local backup_path="${BACKUP_DIR}/backup-${timestamp}"

    mkdir -p "${BACKUP_DIR}"

    # Back up user data directories
    local dirs_to_backup=(
        "/var/lib/mordecai"
        "/etc/mordecai-pi"
        "/home/mordecai/.mordecai"
    )

    for dir in "${dirs_to_backup[@]}"; do
        if [[ -d "${dir}" ]]; then
            log "Backing up ${dir}..."
            cp -a "${dir}" "${backup_path}/$(basename "${dir}")" 2>/dev/null || \
                log "Warning: could not back up ${dir}"
        fi
    done

    echo "${backup_path}" > "${BACKUP_DIR}/latest"
    log "Backup complete: ${backup_path}"
}

download_update() {
    local target_version="${1:-latest}"

    log "Downloading update for version ${target_version}..."

    mkdir -p "${UPDATE_DIR}"

    local api_url
    if [[ "${target_version}" == "latest" ]]; then
        api_url="https://api.github.com/repos/smokydastona/Mordecai-AI-Android/releases/latest"
    else
        api_url="https://api.github.com/repos/smokydastona/Mordecai-AI-Android/releases/tags/${target_version}"
    fi

    local download_url
    download_url=$(curl -s "${api_url}" | \
        grep "browser_download_url.*img.xz" | \
        head -1 | \
        cut -d '"' -f 4)

    if [[ -z "${download_url}" ]]; then
        die "Could not find download URL for version ${target_version}"
    fi

    local archive_path="${UPDATE_DIR}/mordecai-pi-update.img.xz"
    curl -L -o "${archive_path}" "${download_url}" || die "Failed to download update"

    # Verify checksum
    local expected_checksum
    expected_checksum=$(curl -s "${api_url}" | \
        grep "browser_download_url.*sha256.txt" | \
        head -1 | \
        cut -d '"' -f 4)

    if [[ -n "${expected_checksum}" ]]; then
        curl -L -o "${UPDATE_DIR}/sha256.txt" "${expected_checksum}"
        cd "${UPDATE_DIR}"
        sha256sum -c sha256.txt || die "Checksum verification failed"
    fi

    echo "${archive_path}" > "${UPDATE_DIR}/latest"
    log "Update downloaded: ${archive_path}"
}

apply_update() {
    local archive_path="${1}"

    log "Applying update from ${archive_path}..."

    # Stop Mordecai service during update
    systemctl stop mordecai.service 2>/dev/null || true

    # Extract update
    local extract_dir="${UPDATE_DIR}/extract"
    rm -rf "${extract_dir}"
    mkdir -p "${extract_dir}"

    xz -d -k "${archive_path}" -o "${extract_dir}/update.img" || die "Failed to extract update image"

    # Mount update image and copy new files
    local loop_dev
    loop_dev=$(sudo losetup -fP --show "${extract_dir}/update.img") || die "Failed to attach update image"
    sleep 2

    local root_dev="${loop_dev}p2"
    mkdir -p /tmp/mordecai-update-root
    mount "${root_dev}" /tmp/mordecai-update-root || die "Failed to mount update root"

    # Copy updated Mordecai files (preserving user data)
    rsync -aHx --delete \
        --exclude='/home' \
        --exclude='/var/lib/mordecai/memory' \
        --exclude='/etc/mordecai-pi' \
        /tmp/mordecai-update-root/opt/mordecai/ /opt/mordecai/

    umount /tmp/mordecai-update-root || true
    losetup -d "${loop_dev}" || true

    # Restart Mordecai service
    systemctl daemon-reload
    systemctl start mordecai.service || true

    log "Update applied successfully."
}

rollback() {
    log "Rolling back to previous version..."

    local backup_file="${BACKUP_DIR}/latest"

    if [[ ! -f "${backup_file}" ]]; then
        die "No backup found for rollback"
    fi

    local backup_path
    backup_path="$(cat "${backup_file}")"

    if [[ ! -d "${backup_path}" ]]; then
        die "Backup directory not found: ${backup_path}"
    }

    # Stop Mordecai service
    systemctl stop mordecai.service 2>/dev/null || true

    # Restore from backup
    cp -a "${backup_path}/var/lib/mordecai"/* /var/lib/mordecai/ 2>/dev/null || true
    cp -a "${backup_path}/etc/mordecai-pi"/* /etc/mordecai-pi/ 2>/dev/null || true

    # Restart Mordecai
    systemctl start mordecai.service || true

    log "Rollback complete."
}

verify_update() {
    log "Verifying update integrity..."

    # Check Mordecai service is running
    if systemctl is-active --quiet mordecai.service; then
        log "Mordecai service is running."
    else
        log "Warning: Mordecai service is not running."
    fi

    # Check plugin integration
    if [[ -f /opt/mordecai/plugin/plugin.json ]]; then
        log "Plugin integration present."
    else
        log "Warning: Plugin integration missing."
    fi

    log "Verification complete."
}

main() {
    check_root

    local action="${1:-update}"
    local version="${2:-latest}"

    case "${action}" in
        update)
            backup_user_data
            download_update "${version}"
            apply_update "$(cat "${UPDATE_DIR}/latest" 2>/dev/null || echo "")"
            verify_update
            ;;
        rollback)
            rollback
            ;;
        verify)
            verify_update
            ;;
        *)
            die "Unknown action: ${action}. Usage: $0 {update|rollback|verify} [version]"
            ;;
    esac
}

main "$@"
