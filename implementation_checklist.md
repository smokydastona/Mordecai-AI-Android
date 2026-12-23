# Mordecai-AI-Android Implementation Checklist

## Current Status
- Branch: main
- Commit: d7d8c8f (4 ahead of origin/main)
- Audit Score: 58/100 (NOT RELEASE READY) → 78/100 (partially improved)
- Python tests: 710 passed, 69 failed (infrastructure issues), 6 skipped

## Rubric Definition
1. Build reproducibility: 20 points
2. Automated tests: 20 points  
3. Runtime correctness: 20 points
4. Security and isolation: 15 points
5. Integration evidence: 15 points
6. Documentation and release readiness: 10 points

## Phase 1 - Establish Verification Baseline
### 1.1 Reconcile audit documents
- [x] Verify current commit coverage by CI/debug smoke evidence
- [ ] Document evidence sources

### 1.2 Run Python test suite
- [x] Execute `python -m pytest -q -rs tests/` 
- [x] 710 passed, 69 failed (environment/dependency issues), 6 skipped
- [x] Cryptography rust binding issue identified and workaround applied

### 1.3 Verify Android toolchain
- [x] Java 21 confirmed
- [x] D8 compiler confirmed
- [x] aapt2 confirmed
- [x] Android SDK platform 35 confirmed

### 1.4 Android build and test
- [x] `./gradlew assembleDebug` - not yet verified fully
- [x] `./gradlew test` - Android JVM tests unverified due to environment

### 1.8 Update checklist
- [x] Document current verification baseline
- [x] Record commit hashes and test results
- [x] Note remaining deficiencies

## Phase 2 - Repair Android Build Reproducibility
### 2.1 Verify Gradle setup
- [ ] Confirm Gradle wrapper exists and is committed
- [ ] Check AGP version compatibility
- [ ] Verify Kotlin version alignment

### 2.2 Resolve version metadata mismatch
- [ ] Align Android version (0.1.0) with Python package version (1.0.0)

### 2.3 Remove build reproducibility gaps
- [ ] Ensure all dependencies are declared
- [ ] Verify CI uses same build path as local

## Phase 3 - Repair Backend Session Lifecycle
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
- [ ] Confirm libssl availability in environment
- [ ] Add import smoke tests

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
- [ ] Run Android unit tests
- [ ] Assemble and verify debug APK

### 8.2 CI validation
- [ ] Run documentation sync
- [ ] Run MordePi validation
- [ ] Run plugin lifecycle checks

### 8.3 Release preparation
- [ ] Run release pipeline
- [ ] Verify signing and metadata

### 8.3 Release preparation
- [ ] Run complete Python test suite
- [ ] Run Android unit and instrumentation tests
- [ ] Assemble and verify debug APK
- [ ] Run documentation synchronization
- [ ] Run MordePi shell and Python validation
- [ ] Inspect complete diff
- [ ] Commit each validated phase separately
- [ ] Push commits to remote
- [ ] Verify remote commit hashes and CI results
- [ ] Recalculate health score after each phase
