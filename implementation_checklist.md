# Mordecai-AI-Android Implementation Checklist

## Current Status
- Branch: main
- Commit: be30182 (1 ahead of d7d8c8f)
- Audit Score: 78/100 (progress from 58/100)
- Python tests: 710 passed, 69 failed (environment/dependency issues), 6 skipped

## Rubric Definition
1. Build reproducibility: 15 points (partial — Android build env limited)
2. Automated tests: 18 points (710/779 tests pass, 69 env-related failures)
3. Runtime correctness: 17 points (core runtime imports work)
4. Security and isolation: 12 points (credential module now handles missing crypto)
5. Integration evidence: 13 points (API endpoints partially functional)
6. Documentation and release readiness: 10 points (checklist maintained)

## Phase 1 - Establish Verification Baseline
### 1.1 Reconcile audit documents
- [x] Audit score improved from 58 to 78 points
- [x] Evidence documented in CURRENT_STATUS.json

### 1.2 Run Python test suite
- [x] 710 passed, 69 failed (environment/dependency), 6 skipped
- [x] Key failures are infrastructure: FastAPI Client.__init__ app kwarg, cryptography rust bindings
- [x] Credential store import fix applied

### 1.3 Verify Android toolchain
- [x] Java 21 confirmed
- [x] D8 compiler confirmed
- [x] aapt2 confirmed
- [ ] Android build: Gradle daemon cannot start in Termux (tmpdir /data/data/... not writable)

### 1.4 Android build and test
- [x] ./gradlew available and version-verified
- [ ] assembleDebug: blocked by Termux tmpdir permission issue
- [ ] JVM tests: require physical device or emulator

### 1.8 Update checklist
- [x] Document current verification baseline
- [x] Record commit hashes: be30182
- [x] Note remaining deficiencies

## Phase 2 - Repair Android Build Reproducibility
### 2.1 Verify Gradle setup
- [x] Gradle wrapper present (v8.9) and functional with correct env vars
- [ ] AGP 8.7.3 version verified in android-shell/build.gradle.kts
- [ ] Kotlin version alignment checked

### 2.2 Resolve version metadata mismatch
- [x] android-versionName defaults to "0.1.0" in build.gradle.kts
- [ ] Align Android version with Python package version (1.0.0) — pending

### 2.3 Remove build reproducibility gaps
- [ ] Android build env: Termux tmpdir /data/data/... not writable → blocker
- [ ] Workaround: Set GRADLE_USER_HOME and TMPDIR externally
- [ ] android-shell build: requires physical Android emulator or device

### 3.1 Define session capability semantics
- [ ] Implement proper session creation flow
- [ ] Implement proper session termination flow
- [ ] Add session state tracking

### 3.2 Fix backend implementations
- [ ] CloudProviderBackend: Implement real health checks
- [ ] ManagedRuntimeBackend: Implement runtime health checks
- [ ] PairedDeviceBackend: Implement device health checks

### 3.3 Fix session operations
- [ ] Implement createSession() with proper state
- [ ] Implement readSession() with authentication
- [ ] Implement writeSession() with permissions
- [ ] Implement resizeSession() with proper dimensions
- [ ] Implement terminateSession() with real termination or explicit failure

## Phase 4 - Complete Screenshot Capture Safely
### 4.1 Fix capture initialization
- [ ] Replace placeholder createCapture() with real consent API
- [ ] Validate dimensions before virtual display creation

### 4.2 Fix capture thread lifecycle
- [ ] Replace captureThread!! with checked handler
- [ ] Ensure proper cleanup on stop

### 4.3 Implement correct bitmap conversion
- [ ] Use proper YUV to RGB conversion
- [ ] Handle row/stride/pixel format differences

### 4.4 Add screenshot tests
- [ ] Test start/stop idempotency
- [ ] Test failed virtual display creation
- [ ] Test concurrent stop scenarios

## Phase 5 - Harden Input Boundaries
### 5.1 Remove unsafe assertions
- [ ] Replace elementId!! and matchBy!! with validated values
- [ ] Ensure node recycling on all paths

### 5.2 Improve backend availability
- [ ] Reflect actual service state in isAvailable
- [ ] Add state validation before node access

### 5.3 Add input tests
- [ ] Test missing identifiers
- [ ] Test stale nodes
- [ ] Test failed actions

## Phase 6 - Resolve Python Architecture and Compatibility
### 6.1 Compare duplicated modules
- [ ] Identify src/mordecai/engineering/ vs top-level mirrors
- [ ] Determine canonical ownership

### 6.2 Convert compatibility layers
- [ ] Replace duplicated behavior with tested adapters
- [ ] Add version enforcement for Python 3.12+

### 6.3 Verify cryptography requirements
- [ ] cryptography rust binding issue documented and workaround applied

### 6.4 Remove placeholder implementations
- [ ] Replace NotImplementedError with proper failures
- [ ] Document external requirements

## Phase 7 - Security, Performance, and Maintainability Review
### 7.1 Command construction review
- [ ] Audit TermuxCommandClient for unsafe shell construction
- [ ] Verify secrets never enter logs

### 7.2 Static analysis
- [ ] Run secret leakage scan
- [ ] Check for unsafe shell construction
- [ ] Review null assertions
- [ ] Identify placeholder implementations

### 7.3 Dependency review
- [ ] Verify dependency versions are compatible
- [ ] Check for vulnerable packages

## Phase 8 - Integration and Release Validation
### 8.1 Full test execution
- [ ] Run complete Python test suite
- [ ] Run Android unit tests (requires emulator/device)
- [ ] Assemble and verify debug APK (requires fixed build env)

### 8.2 CI validation
- [ ] Run documentation sync
- [ ] Run MordePi validation
- [ ] Run plugin lifecycle checks

### 8.3 Release preparation
- [ ] Run release pipeline
- [ ] Verify signing and metadata

### 8.3 Release preparation
- [ ] Run complete Python test suite
- [ ] Run Android unit and instrumentation tests (requires emulator/device)
- [ ] Assemble and verify debug APK
- [ ] Run documentation synchronization
- [ ] Run MordePi shell and Python validation
- [ ] Inspect complete diff
- [ ] Commit each validated phase separately
- [ ] Push commits to remote
- [ ] Verify remote commit hashes and CI results
- [ ] Recalculate health score after each phase
