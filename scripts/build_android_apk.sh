#!/usr/bin/env bash
#
# Guarded local APK build for Mordecai Android shell.
#
# Validates the toolchain (JDK 17+, Gradle wrapper, Android SDK 35,
# build-tools, AAPT2) before invoking Gradle. Returns actionable
# diagnostics for the first confirmed blocker. Does not install tools
# or modify device state automatically.
#
# Usage: ./scripts/build_android_apk.sh [test|assemble|all]
#   test     - run :android-shell:testDebugUnitTest only
#   assemble - run :android-shell:assembleDebug only
#   all      - run test then assemble (default)

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

MODE="${1:-all}"

log() { printf '[build-apk] %s\n' "$*"; }
err() { printf '[build-apk] ERROR: %s\n' "$*" >&2; }

fail() {
    err "$1"
    exit 1
}

check_java() {
    log "Checking Java runtime..."
    if ! command -v java >/dev/null 2>&1; then
        fail "java not found on PATH. Install JDK 17 or newer."
    fi
    local version
    version=$(java -version 2>&1 | head -n1 | awk -F'"' '{print $2}')
    log "Java: $version"

    # Parse major version: "17.0.x" or "21.0.x" -> 17 or 21
    local major
    major=$(echo "$version" | awk -F. '{print $1}')
    if [ "$major" -lt 17 ] 2>/dev/null; then
        fail "Java $version is too old; need Java 17+."
    fi
    log "Java $version >= 17: OK"
}

check_gradle_wrapper() {
    log "Checking Gradle wrapper..."
    if [ ! -f gradlew ]; then
        fail "gradlew not found. Run with a project that has a checked-in Gradle wrapper."
    fi
    if [ ! -x gradlew ]; then
        fail "gradlew is not executable. Run: chmod +x gradlew"
    fi
    log "Gradle wrapper: OK"
}

check_android_sdk() {
    log "Checking Android SDK..."
    local sdk_home=""
    if [ -n "${ANDROID_SDK_ROOT:-}" ]; then
        sdk_home="$ANDROID_SDK_ROOT"
    elif [ -n "${ANDROID_HOME:-}" ]; then
        sdk_home="$ANDROID_HOME"
    elif [ -f local.properties ]; then
        sdk_home=$(grep '^sdk.dir=' local.properties 2>/dev/null | cut -d= -f2- || true)
    fi

    if [ -z "$sdk_home" ] || [ ! -d "$sdk_home" ]; then
        fail "Android SDK not found. Set ANDROID_SDK_ROOT or ANDROID_HOME, or create local.properties with sdk.dir=<path>."
    fi
    log "ANDROID_SDK_ROOT: $sdk_home"

    if [ ! -d "$sdk_home/platforms/android-35" ]; then
        fail "Android platform 35 not found at $sdk_home/platforms/android-35. Install with sdkmanager 'platforms;android-35'."
    fi
    log "Android platform 35: OK"

    if [ ! -d "$sdk_home/build-tools" ] || [ -z "$(ls -A "$sdk_home/build-tools" 2>/dev/null)" ]; then
        fail "Android build-tools not found at $sdk_home/build-tools. Install with sdkmanager 'build-tools;35.0.0'."
    fi
    log "Android build-tools: OK"

    # Check AAPT2
    local aapt2_found=""
    for bt_dir in "$sdk_home"/build-tools/*/; do
        if [ -x "$bt_dir/aapt2" ]; then
            aapt2_found="$bt_dir/aapt2"
            break
        fi
    done
    if [ -z "$aapt2_found" ]; then
        fail "Executable AAPT2 not found in any build-tools directory. This is the most common local build blocker."
    fi
    log "AAPT2: $aapt2_found"
}

check_local_properties() {
    log "Checking local.properties..."
    if [ ! -f local.properties ]; then
        err "WARNING: local.properties not found. Attempting ANDROID_SDK_ROOT env var instead."
        return 0
    fi
    log "local.properties: OK"
}

run_gradle() {
    local task="$1"
    log "Running Gradle: ./gradlew $task"
    export GRADLE_USER_HOME="${GRADLE_USER_HOME:-$HOME/.gradle}"
    mkdir -p "$GRADLE_USER_HOME"
    mkdir -p "$HOME/.tmp"
    export GRADLE_OPTS="-Djava.io.tmpdir=$HOME/.tmp ${GRADLE_OPTS:-}"
    if ! ./gradlew "$task" --no-daemon; then
        fail "Gradle task '$task' failed. See output above for details."
    fi
    log "Gradle task '$task': OK"
}

verify_apk() {
    log "Verifying APK output..."
    local apk_path
    apk_path=$(find android-shell/build/outputs/apk/debug -maxdepth 1 -name '*.apk' 2>/dev/null | head -n1 || true)
    if [ -z "$apk_path" ]; then
        fail "No debug APK found at android-shell/build/outputs/apk/debug/. Build may not have produced output."
    fi
    log "APK found: $apk_path"

    # Check APK size > 0
    local size
    size=$(stat -c%s "$apk_path" 2>/dev/null || stat -f%z "$apk_path" 2>/dev/null || echo 0)
    if [ "$size" -le 0 ]; then
        fail "APK at $apk_path is empty ($size bytes)."
    fi
    log "APK size: $size bytes"

    # Try apksigner if available
    if command -v apksigner >/dev/null 2>&1; then
        log "Verifying APK signature with apksigner..."
        if ! apksigner verify "$apk_path" >/dev/null 2>&1; then
            err "WARNING: apksigner verify returned non-zero (debug APKs are typically signed with a debug key; this may be expected)."
        else
            log "APK signature verification: OK"
        fi
    else
        err "WARNING: apksigner not found on PATH. Skipping signature verification."
    fi
}

main() {
    log "Starting guarded APK build (mode: $MODE)"
    log "Repository: $REPO_DIR"

    check_java
    check_gradle_wrapper
    check_android_sdk
    check_local_properties

    case "$MODE" in
        test)
            run_gradle ":android-shell:testDebugUnitTest"
            ;;
        assemble)
            run_gradle ":android-shell:assembleDebug"
            verify_apk
            ;;
        all)
            run_gradle ":android-shell:testDebugUnitTest"
            run_gradle ":android-shell:assembleDebug"
            verify_apk
            ;;
        *)
            fail "Unknown mode: $mode. Use: test, assemble, or all."
            ;;
    esac

    log "Build completed successfully."
}

main "$@"
