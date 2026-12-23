#!/usr/bin/env bash
# Mordecai OS — Raspberry Pi Edition first-boot configuration
# Runs once on first boot to configure Wi-Fi, hostname, user, and SSH.
# After successful completion, the pending flag is removed so this won't run again.

set -euo pipefail

CONFIG_DIR="/etc/mordecai-pi/first-boot"
CONFIG_FILE="${CONFIG_DIR}/config.yaml"
PENDING_FLAG="${CONFIG_DIR}/pending"
STATE_DIR="/var/lib/mordecai-pi/first-boot"

log() {
    echo "[first-boot] $*"
}

die() {
    echo "[first-boot] ERROR: $*" >&2
    exit 1
}

load_config() {
    if [[ -f "${CONFIG_FILE}" ]]; then
        log "Loading first-boot configuration from ${CONFIG_FILE}"
        # Simple YAML-like parser for key: value pairs
        while IFS=':' read -r key value; do
            key="$(echo "${key}" | xargs)"
            value="$(echo "${value}" | xargs)"
            case "${key}" in
                hostname) FIRST_BOOT_HOSTNAME="${value}" ;;
                wifi_ssid) FIRST_BOOT_WIFI_SSID="${value}" ;;
                wifi_password) FIRST_BOOT_WIFI_PASSWORD="${value}" ;;
                username) FIRST_BOOT_USERNAME="${value}" ;;
                enable_ssh) FIRST_BOOT_ENABLE_SSH="${value}" ;;
            esac
        done < "${CONFIG_FILE}"
    fi
}

setup_hostname() {
    local hostname="${FIRST_BOOT_HOSTNAME:-mordecai-pi}"
    log "Setting hostname to ${hostname}..."
    echo "${hostname}" > /etc/hostname
    hostnamectl set-hostname "${hostname}" 2>/dev/null || hostname "${hostname}"
    # Update /etc/hosts
    if ! grep -q "${hostname}" /etc/hosts; then
        echo "127.0.1.1 ${hostname}" >> /etc/hosts
    fi
    log "Hostname set."
}

setup_wifi() {
    local ssid="${FIRST_BOOT_WIFI_SSID:-}"
    local psk="${FIRST_BOOT_WIFI_PASSWORD:-}"

    if [[ -z "${ssid}" ]]; then
        log "No Wi-Fi SSID configured. Skipping Wi-Fi setup."
        return 0
    fi

    log "Configuring Wi-Fi: ${ssid}..."

    # Use nmcli if available, otherwise wpa_supplicant
    if command -v nmcli &>/dev/null; then
        nmcli device wifi connect "${ssid}" password "${psk}" 2>/dev/null || \
            log "Warning: nmcli Wi-Fi connection failed, trying wpa_supplicant..."
    fi

    if [[ -z "${psk}" ]]; then
        cat > /etc/wpa_supplicant/wpa_supplicant.conf << EOF
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1
country=US

network={
    ssid="${ssid}"
    key_mgmt=NONE
}
EOF
    else
        cat > /etc/wpa_supplicant/wpa_supplicant.conf << EOF
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1
country=US

network={
    ssid="${ssid}"
    psk="${psk}"
}
EOF
    fi

    log "Wi-Fi configured."
}

setup_user() {
    local username="${FIRST_BOOT_USERNAME:-mordecai}"

    log "Creating user ${username}..."

    if id "${username}" &>/dev/null; then
        log "User ${username} already exists."
    else
        useradd -m -s /bin/bash -G sudo,video,audio,docker,gpio,i2c,spi "${username}" || \
            die "Failed to create user ${username}"
        log "User ${username} created."
    fi

    # Set password if not already set
    if ! passwd -S "${username}" 2>/dev/null | grep -q "P\|L"; then
        echo "${username}:mordecai" | chpasswd || log "Warning: could not set password for ${username}"
        log "Default password set for ${username} (change on first login)."
    fi

    # Add to sudoers
    echo "${username} ALL=(ALL) NOPASSWD:ALL" > "/etc/sudoers.d/${username}" 2>/dev/null || true
    chmod 440 "/etc/sudoers.d/${username}" 2>/dev/null || true

    log "User setup complete."
}

setup_ssh() {
    local enable="${FIRST_BOOT_ENABLE_SSH:-false}"

    if [[ "${enable}" != "true" ]]; then
        log "SSH not enabled on first boot. Skipping."
        return 0
    fi

    log "Enabling SSH..."

    # Enable SSH service
    systemctl enable ssh 2>/dev/null || update-rc.d ssh enable 2>/dev/null || true
    systemctl start ssh 2>/dev/null || service ssh start 2>/dev/null || true

    # Generate host keys if missing
    ssh-keygen -A 2>/dev/null || true

    log "SSH enabled."
}

setup_mordecai() {
    log "Configuring Mordecai runtime..."

    local mode
    mode="$(cat /etc/mordecai-pi/mode.conf 2>/dev/null | grep MORDECAI_MODE | cut -d= -f2 || echo "desktop")"
    log "Mordecai mode: ${mode}"

    # Enable Mordecai service
    systemctl enable mordecai.service 2>/dev/null || true
    systemctl enable mordecai-pi-first-boot.service 2>/dev/null || true

    # Create Mordecai directories
    mkdir -p /var/lib/mordecai/memory
    mkdir -p /var/lib/mordecai/config
    mkdir -p /var/log/mordecai
    mkdir -p /home/mordecai/.mordecai 2>/dev/null || true

    # Set ownership
    chown -R "${FIRST_BOOT_USERNAME:-mordecai}:${FIRST_BOOT_USERNAME:-mordecai}" \
        /var/lib/mordecai /var/log/mordecai 2>/dev/null || true

    log "Mordecai runtime configured."
}

mark_complete() {
    log "Marking first-boot as complete..."
    rm -f "${PENDING_FLAG}"
    mkdir -p "${STATE_DIR}"
    echo "$(date -Iseconds)" > "${STATE_DIR}/completed"
    systemctl disable mordecai-pi-first-boot.service 2>/dev/null || true
    log "First-boot complete. System will not reconfigure on next boot."
}

main() {
    log "=== Mordecai Pi First Boot Configuration ==="

    if [[ ! -f "${PENDING_FLAG}" ]]; then
        log "First-boot already completed. Skipping."
        exit 0
    fi

    load_config
    setup_hostname
    setup_wifi
    setup_user
    setup_ssh
    setup_mordecai
    mark_complete

    log "=== First boot configuration finished ==="
    log "Please reboot to apply all changes."
}

main "$@"
