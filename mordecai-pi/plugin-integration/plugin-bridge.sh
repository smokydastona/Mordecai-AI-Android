#!/usr/bin/env bash
# Mordecai OS — Raspberry Pi Edition plugin bridge
# Connects the Pi OS edition to the host-independent mordecai-plugin architecture.
# Ensures the same plugin protocol used by mobile and desktop is available on Pi.

set -euo pipefail

PLUGIN_ROOT="/opt/mordecai/plugin"
MCP_SERVER="${PLUGIN_ROOT}/mcp/server.py"
MCP_HTTP_SERVER="${PLUGIN_ROOT}/mcp/http_server.py"
CONFIG_FILE="/etc/mordecai-pi/plugins/config.json"

log() {
    echo "[plugin-bridge] $*"
}

start_mcp_stdio() {
    log "Starting MCP stdio server..."
    python3 "${MCP_SERVER}" &
    echo $! > /var/run/mordecai-plugin-stdio.pid
}

start_mcp_http() {
    log "Starting MCP HTTP server on http://127.0.0.1:8765/mcp..."
    python3 "${MCP_HTTP_SERVER}" &
    echo $! > /var/run/mordecai-plugin-http.pid
}

sync_plugin_config() {
    log "Synchronizing plugin configuration..."

    mkdir -p /etc/mordecai-pi/plugins

    if [[ ! -f "${CONFIG_FILE}" ]]; then
        cat > "${CONFIG_FILE}" << 'EOF'
{
  "plugin_root": "/opt/mordecai/plugin",
  "mcp_stdio_command": ["python3", "/opt/mordecai/plugin/mcp/server.py"],
  "mcp_http_endpoint": "http://127.0.0.1:8765/mcp",
  "sync_with_mobile": true,
  "auto_discover": true
}
EOF
    fi

    log "Plugin configuration synchronized."
}

discover_plugins() {
    log "Discovering available plugins..."

    local plugin_skills_dir="${PLUGIN_ROOT}/skills"
    if [[ -d "${plugin_skills_dir}" ]]; then
        for skill in "${plugin_skills_dir}"/*; do
            if [[ -f "${skill}/SKILL.md" ]]; then
                local skill_name
                skill_name="$(basename "${skill}")"
                log "Found plugin skill: ${skill_name}"
            fi
        done
    fi
}

main() {
    local action="${1:-start}"

    case "${action}" in
        start)
            sync_plugin_config
            start_mcp_stdio
            start_mcp_http
            discover_plugins
            log "Plugin bridge started."
            ;;
        stop)
            if [[ -f /var/run/mordecai-plugin-stdio.pid ]]; then
                kill "$(cat /var/run/mordecai-plugin-stdio.pid)" 2>/dev/null || true
                rm -f /var/run/mordecai-plugin-stdio.pid
            fi
            if [[ -f /var/run/mordecai-plugin-http.pid ]]; then
                kill "$(cat /var/run/mordecai-plugin-http.pid)" 2>/dev/null || true
                rm -f /var/run/mordecai-plugin-http.pid
            fi
            log "Plugin bridge stopped."
            ;;
        status)
            if [[ -f /var/run/mordecai-plugin-stdio.pid ]] && kill -0 "$(cat /var/run/mordecai-plugin-stdio.pid)" 2>/dev/null; then
                log "MCP stdio: running"
            else
                log "MCP stdio: not running"
            fi
            if [[ -f /var/run/mordecai-plugin-http.pid ]] && kill -0 "$(cat /var/run/mordecai-plugin-http.pid)" 2>/dev/null; then
                log "MCP HTTP: running"
            else
                log "MCP HTTP: not running"
            fi
            ;;
        *)
            echo "Usage: $0 {start|stop|status}"
            exit 1
            ;;
    esac
}

main "$@"
