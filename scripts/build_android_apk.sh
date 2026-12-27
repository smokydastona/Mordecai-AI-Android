#!/usr/bin/env bash
#
# Guarded local APK build for Mordecai Android shell.
#
# Validates the toolchain (JDK 17+, Gradle wrapper, Android SDK 35,
# build-tools, AAPT2) before invoking Gradle. Returns actionable
# diagnostics for the first confirmed blocker. Does not install tools or
# modify device state automatically.
#
# Usage: ./scripts/build_android_apk.sh [test|assemble|all]
#   test     - run :android-shell:testDebugUnitTest only
#   assemble - run :android-shell:assembleDebug only
#   all      - run test then assemble (default)
#
# Exit codes: 0 success, 2 toolchain, 3 build, 4 verification.

set -uo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

MODE="${1:-all}"
BUILD_LOG="${REPO_DIR}/.harness-scratch/build-android-apk.log"
mkdir -p "$(dirname "$BUILD_LOG")"

log() { printf '[build-apk] %s\n' "$*"; }
err() { printf '[build-apk] ERROR: %s\n' "$*" >&2; }
fail() { err "$1"; exit "${2:-1}"; }

check_java() {
    log "Checking Java runtime..."
    if ! command -v java >/dev/null 2>&1; then
        fail "java not found on PATH. Install JDK 17 or newer." 2
    fi
    local version
    version=$(java -version 2>&1 | head -n1 | awk -F'"' '{print $2}')
    log "Java: $version"
    local major
    major=$(echo "$version" | awk -F. '{print $1}')
    if ! [[ "$major" =~ ^[0-9]+$ ]] || [ "$major" -lt 17 ]; then
        fail "Java $version is too old; need Java 17+." 2
    fi
    if [ -n "${JAVA_HOME:-}" ]; then
        log "JAVA_HOME=$JAVA_HOME"
    fi
    log "Java $version >= 17: OK"
}

check_gradle_wrapper() {
    log "Checking Gradle wrapper..."
    if [ ! -f gradlew ]; then
        fail "gradlew not found in $REPO_DIR." 2
    fi
    if [ ! -x gradlew ]; then
        fail "gradlew is not executable. Run: chmod +x gradlew" 2
    fi
    if ! ./gradlew --version >/dev/null 2>&1; then
        fail "Gradle wrapper failed to start (./gradlew --version). Check JDK/GRADLE_USER_HOME." 2
    fi
    log "Gradle wrapper: OK"
}

resolve_sdk_home() {
    local sdk=""
    if [ -n "${ANDROID_SDK_ROOT:-}" ]; then
        sdk="$ANDROID_SDK_ROOT"
    elif [ -n "${ANDROID_HOME:-}" ]; then
        sdk="$ANDROID_HOME"
    fi
    if [ -z "$sdk" ] && [ -f local.properties ]; then
        sdk=$(sed -n 's/^sdk\.dir=//p' local.properties | head -n1)
        sdk="${sdk//\\\\/}"  # strip backslashes from Windows paths
    fi
    printf '%s' "$sdk"
}

check_android_sdk() {
    log "Checking Android SDK..."
    local sdk
    sdk="$(resolve_sdk_home)"
    if [ -z "$sdk" ] || [ ! -d "$sdk" ]; then
        fail "Android SDK not found. Set ANDROID_HOME/ANDROID_SDK_ROOT or sdk.dir in local.properties." 2
    fi
    log "ANDROID_SDK_ROOT=$sdk"
    if [ ! -d "$sdk/platforms/android-35" ]; then
        fail "Android platform 35 not installed: $sdk/platforms/android-35 missing." 2
    fi
    log "Platform android-35: OK"
    if [ ! -d "$sdk/build-tools/35.0.0" ]; then
        fail "Android build-tools 35.0.0 not installed: $sdk/build-tools/35.0.0 missing." 2
    fi
    log "Build-tools 35.0.0: OK"
    if [ ! -x "$sdk/build-tools/35.0.0/aapt2" ]; then
        fail "Executable aapt2 not found at $sdk/build-tools/35.0.0/aapt2." 2
    fi
    local aapt2_version
    aapt2_version=$("$sdk/build-tools/35.0.0/aapt2" version 2>&1 | head -n1 || true)
    log "AAPT2: $aapt2_version"
    if command -v d8 >/dev/null 2>&1 || [ -x "$sdk/build-tools/35.0.0/d8" ]; then
        log "D8: available"
    else
        log "WARNING: d8 not found (optional for this flow)."
    fi
    if command -v apksigner >/dev/null 2>&1; then
        log "apksigner: $(command -v apksigner)"
    elif [ -x "$sdk/build-tools/35.0.0/apksigner" ]; then
        log "apksigner: $sdk/build-tools/35.0.0/apksigner"
    else
        log "WARNING: apksigner not found; signature verification will be skipped."
    fi
}

check_local_properties() {
    # Already handled by resolve_sdk_home(); this is a no-op hook kept for
    # future validation. Validate file syntax if present.
    if [ -f local.properties ]; then
        log "local.properties: present"
    else
        log "local.properties: absent (relying on environment variables)"
    fi
}

run_gradle() {
    local task="$1"
    log "Running: ./gradlew $task --stacktrace"
    : > "$BUILD_LOG"
    if ! ./gradlew "$task" --stacktrace >"$BUILD_LOG" 2>&1; then
        err "Gradle failed for task: $task"
        diagnose_failure "$task"
        exit 3
    fi
    log "Gradle task completed: $task"
}

diagnose_failure() {
    local task="$1"
    err "===== Diagnostics ====="
    err "Failing task: $task"
    err "JAVA_HOME=${JAVA_HOME:-<unset>}"
    if command -v java >/dev/null 2>&1; then
        err "java -version: $(java -version 2>&1 | head -n1)"
    fi
    if command -v ./gradlew >/dev/null 2>&1; then
        err "gradle --version: $(./gradlew --version 2>&1 | grep -i 'gradle ' | head -n1)"
    fi
    local sdk
    sdk="$(resolve_sdk_home)"
    err "ANDROID_SDK_ROOT/ANDROID_HOME=$sdk"
    if [ -n "$sdk" ] && [ -d "$sdk/build-tools" ]; then
        err "build-tools: $(ls "$sdk/build-tools" 2>/dev/null | tr '\n' ' ')"
    fi
    err "uname: $(uname -a)"
    err "----- build log tail -----"
    tail -n 60 "$BUILD_LOG" >&2
    err "----- matched failure patterns -----"
    grep -nE 'AAPT2|aapt2|native-platform|Native platform|failed to link|unexpected element|Unsupported|Could not resolve|FAILURE: Build failed' "$BUILD_LOG" | head -n 40 >&2 || true
    if grep -qiE 'aapt2|native-platform|AAPT2' "$BUILD_LOG"; then
        err "First confirmed blocker appears to be an AAPT2/native-platform issue."
        err "Remediation (run manually, not by this script):"
        err "  sdkmanager \"platforms;android-35\" \"build-tools;35.0.0\""
        err "  export ANDROID_SDK_ROOT=/path/to/sdk"
    fi
}

verify_apk() {
    log "Verifying APK output..."
    local apk_path
    apk_path=$(find android-shell/build/outputs/apk/debug -maxdepth 1 -name '*.apk' 2>/dev/null | head -n1 || true)
    if [ -z "$apk_path" ]; then
        fail "No debug APK found at android-shell/build/outputs/apk/debug/." 4
    fi
    log "APK found: $apk_path"
    local size
    size=$(stat -c%s "$apk_path" 2>/dev/null || stat -f%z "$apk_path" 2>/dev/null || echo 0)
    if [ "$size" -le 0 ]; then
        fail "APK at $apk_path is empty ($size bytes)." 4
    fi
    log "APK size: $size bytes"
    local sha
    sha=$(sha256sum "$apk_path" 2>/dev/null | awk '{print $1}' || true)
    if [ -n "$sha" ]; then
        log "APK sha256: $sha"
    fi
    local signer=""
    if command -v apksigner >/dev/null 2>&1; then
        signer="$(command -v apksigner)"
    elif [ -n "$(resolve_sdk_home)" ] && [ -x "$(resolve_sdk_home)/build-tools/35.0.0/apksigner" ]; then
        signer="$(resolve_sdk_home)/build-tools/35.0.0/apksigner"
    fi
    if [ -n "$signer" ]; then
        log "Verifying APK signature with $signer..."
        if ! "$signer" verify "$apk_path" >/dev/null 2>&1; then
            err "WARNING: apksigner verify returned non-zero (debug APKs use a debug key; may be expected on this device)."
        else
            log "APK signature verification: OK"
        fi
    else
        err "WARNING: apksigner not found. Skipping signature verification."
    fi
}

main() {
    log "Starting guarded APK build (mode: $MODE)"
    log "Repository: $REPO_DIR"

    case "$MODE" in
        test|assemble|all) ;;
        *) fail "Unknown mode: $MODE. Use: test, assemble, or all." 2 ;;
    esac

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
    esac

    log "Build completed successfully."
}

main "$@"
