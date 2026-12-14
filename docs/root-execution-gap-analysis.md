# Root Execution Gap Analysis

Latest audit start: commit `09e4bb71a227ea225aa5a68d934b79fb27d11d84` on `main`.

## Reusable Existing Components

- `src/mordecai/unlock_intel/device_profile.py`: evidence-backed read-only fingerprint collection.
- `src/mordecai/unlock_intel/root_engine.py`: discovery, consent, operation blocking, recovery classification and audit hash chain.
- `src/mordecai/unlock_intel/capability_profiles.py`: limited exact-family profiles.
- `src/mordecai/engineering/android_tools.py`: ADB discovery, APK install/launch and environment detection.
- `src/mordecai/android_control.py`: allowlisted ADB action dispatch and policy validation.
- `src/mordecai/engineering/remote_worker.py` and `remote_client.py`: host approval, challenge-response, TLS and mTLS boundaries.
- Compose Devices dashboard and onboarding: existing root and device surfaces.

## Missing P0 Components

- Typed device operation contracts covering the full operation lifecycle.
- Device-bound persistent operation journal and state-transition validation.
- Strict registered procedure registry.
- Artifact acquisition, SHA-256, provenance, signature, archive and redirect verification.
- Durable consent binding to device, procedure, artifact hashes and partition targets.
- Validated ADB/fastboot executable discovery and serial binding.
- Partition and bootloader operation adapters behind explicit authorization.
- Independent post-operation state verification.
- Physical-host execution boundary and disconnect/reconnect handling.

## Required Architecture

Discovery, authorization, acquisition, execution, verification and recovery remain separate. The AI model proposes operations only. The deterministic registry decides whether a procedure exists and whether context matches. The Android UI or separately approved physical-device control session performs destructive confirmation.

## Fail-Closed Boundaries

- No exploit payload acquisition or execution.
- No generic shell command exposed to the AI or operation registry.
- No firmware, partition or bootloader write without exact identity, verified artifact, approved procedure, individual consent and independent post-check.
- No claim of success from exit status alone.
- No unverified universal manufacturer support.

## Implementation Checklist

1. Add typed operation, artifact, consent, journal and procedure contracts.
2. Replace in-memory-only coordinator behavior with durable journal and duplicate prevention.
3. Add validated platform-tools discovery and serial-bound read-only fastboot/ADB commands.
4. Add artifact acquisition and verification with independent expected hashes.
5. Add registry entries only for documented procedures with manufacturer/revision evidence.
6. Add operation execution behind separate explicit authorization.
7. Add state verification and recovery instructions.
8. Add fake executable adapters and simulated devices.
9. Add Compose status and confirmation surfaces.
10. Add API/MCP contracts and physical validation matrix.
