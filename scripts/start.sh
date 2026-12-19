#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

SCRIPT_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_ROOT="${MORDECAI_INSTALL_ROOT:-$(cd "${SCRIPT_HOME}/.." && pwd)}"
ENV_FILE="${INSTALL_ROOT}/.env"

if [ -f "${ENV_FILE}" ]; then
  # shellcheck disable=SC1090
  . "${ENV_FILE}"
fi

# Accept an ephemeral, base64-encoded API key from TermuxCommandClient.
# Decode it and persist to the app-private .env (mode 600) so the backend
# can read it via pydantic-settings env_file. Do NOT export it as a
# plaintext environment variable visible to /proc/<pid>/environ.
if [ -n "${MORDECAI_OPENAI_API_KEY_B64:-}" ]; then
  MORDECAI_OPENAI_API_KEY="$(printf '%s' "${MORDECAI_OPENAI_API_KEY_B64}" | base64 -d)"
  # Rewrite .env with the API key, preserving existing entries and mode 600.
  tmp_env="${ENV_FILE}.tmp"
  if [ -f "${ENV_FILE}" ]; then
    grep -v '^MORDECAI_OPENAI_API_KEY=' "${ENV_FILE}" > "${tmp_env}" || true
  else
    : > "${tmp_env}"
  fi
  printf 'MORDECAI_OPENAI_API_KEY=%s\n' "${MORDECAI_OPENAI_API_KEY}" >> "${tmp_env}"
  chmod 600 "${tmp_env}"
  mv -f "${tmp_env}" "${ENV_FILE}"
  # Unset the shell variable so it is not exported to the backend process.
  unset MORDECAI_OPENAI_API_KEY_B64
fi

INSTALL_ROOT="${MORDECAI_INSTALL_ROOT:-${INSTALL_ROOT}}"
BACKEND_DIR="${MORDECAI_WORKSPACE_DIR:-${INSTALL_ROOT}/backend}"
ENV_DIR="${INSTALL_ROOT}/env"
DATA_DIR="${MORDECAI_DATA_DIR:-${INSTALL_ROOT}/data}"
STATE_DIR="${MORDECAI_STATE_DIR:-${DATA_DIR}/state}"
LOG_DIR="${MORDECAI_LOG_DIR:-${DATA_DIR}/logs}"
TOOLS_DIR="${INSTALL_ROOT}/tools"
TOOLS_BIN_DIR="${TOOLS_DIR}/bin"
PROOT_DISTRO="${MORDECAI_PROOT_DISTRO:-ubuntu-24.04}"
PID_FILE="${LOG_DIR}/backend.pid"
LOG_FILE="${LOG_DIR}/backend.log"
SERVICE_HOST="${MORDECAI_SERVICE_HOST:-127.0.0.1}"
SERVICE_PORT="${MORDECAI_SERVICE_PORT:-8000}"
HEALTH_URL="http://${SERVICE_HOST}:${SERVICE_PORT}/health"

SERVICE_HOST="${MORDECAI_SERVICE_HOST:-127.0.0.1}"
SERVICE_PORT="${MORDECAI_SERVICE_PORT:-8000}"
HEALTH_URL="http://${SERVICE_HOST}:${SERVICE_PORT}/health"

run_in_distro() {
  local command="$1"
  proot-distro login "${PROOT_DISTRO}" --shared-tmp -- /bin/bash -lc "${command}"
}

runtime_python_platform() {
  run_in_distro "'${ENV_DIR}/bin/python' -c 'import sysconfig; print(sysconfig.get_platform())'"
}

mkdir -p "${DATA_DIR}" "${STATE_DIR}" "${LOG_DIR}"

if [ ! -d "${BACKEND_DIR}" ]; then
  printf '%s\n' "Backend directory not found at ${BACKEND_DIR}. Run scripts/proot-setup.sh first." >&2
  exit 1
fi

if ! proot-distro login "${PROOT_DISTRO}" --shared-tmp -- /usr/bin/env true >/dev/null 2>&1; then
  printf '%s\n' "proot distro ${PROOT_DISTRO} is not installed. Run scripts/proot-setup.sh first." >&2
  exit 1
fi

if ! run_in_distro "test -x '${ENV_DIR}/bin/python'"; then
  printf '%s\n' "Python environment not found at ${ENV_DIR} inside ${PROOT_DISTRO}. Run scripts/proot-setup.sh first." >&2
  exit 1
fi

runtime_platform="$(runtime_python_platform)"
if printf '%s' "${runtime_platform}" | grep -qi 'android'; then
  printf '%s\n' "Python environment at ${ENV_DIR} is Android-native (${runtime_platform}). Rerun scripts/proot-setup.sh so it can rebuild the environment inside ${PROOT_DISTRO}." >&2
  exit 1
fi

if [ -f "${PID_FILE}" ]; then
  existing_pid="$(cat "${PID_FILE}")"
  if [ -n "${existing_pid}" ] && kill -0 "${existing_pid}" 2>/dev/null; then
    printf 'Mordecai is already running at http://%s:%s (pid %s).\n' "${SERVICE_HOST}" "${SERVICE_PORT}" "${existing_pid}"
    exit 0
  fi
  rm -f "${PID_FILE}"
fi

export MORDECAI_INSTALL_ROOT="${INSTALL_ROOT}"
export MORDECAI_WORKSPACE_DIR="${BACKEND_DIR}"
export MORDECAI_DATA_DIR="${DATA_DIR}"
export MORDECAI_STATE_DIR="${STATE_DIR}"
export MORDECAI_LOG_DIR="${LOG_DIR}"
export MORDECAI_MODE="${MORDECAI_MODE:-mode-a}"
export MORDECAI_SERVICE_HOST="${SERVICE_HOST}"
export MORDECAI_SERVICE_PORT="${SERVICE_PORT}"
export MORDECAI_ENABLE_ANDROID_CONTROL="${MORDECAI_ENABLE_ANDROID_CONTROL:-false}"
export MORDECAI_ENABLE_ADVANCED_SELF_IMPROVEMENT="${MORDECAI_ENABLE_ADVANCED_SELF_IMPROVEMENT:-false}"
export MORDECAI_ENABLE_DAEMON_MODE="${MORDECAI_ENABLE_DAEMON_MODE:-false}"
export MORDECAI_ALLOW_GIT_PUSH="${MORDECAI_ALLOW_GIT_PUSH:-false}"
export MORDECAI_PROOT_DISTRO="${PROOT_DISTRO}"
export PATH="${TOOLS_BIN_DIR}:${ENV_DIR}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

cd "${BACKEND_DIR}"
nohup proot-distro login "${PROOT_DISTRO}" --shared-tmp -- /usr/bin/env \
  MORDECAI_INSTALL_ROOT="${INSTALL_ROOT}" \
  MORDECAI_WORKSPACE_DIR="${BACKEND_DIR}" \
  MORDECAI_DATA_DIR="${DATA_DIR}" \
  MORDECAI_STATE_DIR="${STATE_DIR}" \
  MORDECAI_LOG_DIR="${LOG_DIR}" \
  MORDECAI_MODE="${MORDECAI_MODE}" \
  MORDECAI_SERVICE_HOST="${MORDECAI_SERVICE_HOST}" \
  MORDECAI_SERVICE_PORT="${MORDECAI_SERVICE_PORT}" \
  MORDECAI_ENABLE_ANDROID_CONTROL="${MORDECAI_ENABLE_ANDROID_CONTROL}" \
  MORDECAI_ENABLE_ADVANCED_SELF_IMPROVEMENT="${MORDECAI_ENABLE_ADVANCED_SELF_IMPROVEMENT}" \
  MORDECAI_ENABLE_DAEMON_MODE="${MORDECAI_ENABLE_DAEMON_MODE}" \
  MORDECAI_ALLOW_GIT_PUSH="${MORDECAI_ALLOW_GIT_PUSH}" \
	  PATH="${PATH}" \
  /bin/bash -lc "cd '${BACKEND_DIR}' && '${ENV_DIR}/bin/python' -m mordecai.main" >> "${LOG_FILE}" 2>&1 &
echo "$!" > "${PID_FILE}"

wait_for_backend_start() {
  local pid="$1"
  local attempt
  for attempt in $(seq 1 30); do
    if [ -n "${pid}" ] && ! kill -0 "${pid}" 2>/dev/null; then
      printf '%s\n' 'Mordecai exited before becoming healthy. Recent backend log output:' >&2
      tail -n 40 "${LOG_FILE}" >&2 || true
      rm -f "${PID_FILE}"
      return 1
    fi
    if curl -fsS "${HEALTH_URL}" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  printf 'Mordecai did not become healthy at %s within the startup window. Recent backend log output:\n' "${HEALTH_URL}" >&2
  tail -n 40 "${LOG_FILE}" >&2 || true
  return 1
}

backend_pid="$(cat "${PID_FILE}")"
if ! wait_for_backend_start "${backend_pid}"; then
  if [ -n "${backend_pid}" ] && kill -0 "${backend_pid}" 2>/dev/null; then
    kill "${backend_pid}" >/dev/null 2>&1 || true
  fi
  rm -f "${PID_FILE}"
  exit 1
fi

printf 'Mordecai started (pid %s).\n' "${backend_pid}"
printf 'Dashboard: http://%s:%s\n' "${SERVICE_HOST}" "${SERVICE_PORT}"
printf 'Runtime layer: %s (%s)\n' 'proot-distro' "${PROOT_DISTRO}"
printf 'Health check: %s\n' "${HEALTH_URL}"
printf 'Log file: %s\n' "${LOG_FILE}"