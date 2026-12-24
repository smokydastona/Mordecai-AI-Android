# CI Remediation Tracker

Source schema: `mordecai-remediation-tracker/v1`
Authorized target branch: `main`
Current remote SHA: `d89da03035e6016bfcf49e8f7e5a5d888d183589`
Current local HEAD: `d89da03035e6016bfcf49e8f7e5a5d888d183589`
Working tree: clean

## Live failure

| Field | Value |
|---|---|
| Repository | https://github.com/smokydastona/Mordecai-AI-Android |
| Branch | `main` |
| Authorized target | `main` |
| Initial commit SHA | `d89da03035e6016bfcf49e8f7e5a5d888d183589` |
| Final commit SHA | `06e68ee` (fix(android): restore pixel token parity and error contrast) |
| Remote commit SHA | `06e68ee` (pushed to origin/main) |
| Failing workflow | CI |
| Failing job | Android Shell Build |
| Failing run | 51632731755 |
| Run URL | https://github.com/smokydastona/Mordecai-AI-Android/actions/runs/51632731755 |
| Tested SHA | `d89da03035e6016bfcf49e8f7e5a5d888d183589` |
| Status | `failure` (repaired in `06e68ee`; awaiting CI rerun on new SHA) |

### Failed tests
191 tests completed, 3 failed:
- `PixelValidationUnitTest > onBrassAndOnErrorMeetsContrastThresholds`
- `TokenParityUnitTest > baseColorTokensMatchJson`
- `TokenParityUnitTest > semanticColorTokensMatchJson`

Passed on this revision:
- Documentation Sync Gate
- MordePi Script Validation
- Lint, Test, and Smoke (ubuntu-latest)
- Lint, Test, and Smoke (windows-latest)
- Parity (dependency report pending upstream results)
- Android Shell Release (skipped due to upstream failure)

Also passed:
- Debug Smoke Bundle run 51632731958

## Repairs in progress

| Defect ID | Workflow | Job | Platform | Root-cause hypothesis | Status |
|---|---|---|---|---|---|
| CI-ANDROID-001 | CI | Android Shell Build | Android / JVM | Pixel design tokens in Kotlin do not match `design-system/tokens/colors.json` under contrast or parity assertions | reproducing |

## Blocked acceptance gates
- Production signing: `BLOCKED` (no authorized signing secret)
- Physical Android device matrix: `BLOCKED` (no authorized hardware)
- Raspberry Pi physical acceptance: `BLOCKED` (no authorized hardware)
- Native local inference: `BLOCKED` (no authorized model artifact/hardware)
- Two-machine TLS/mTLS acceptance: `BLOCKED` (no authorized worker credentials)
- Live AndroidHarness plugin-manager acceptance: `BLOCKED` (requires live installer acceptance)
- End-to-end accessibility acceptance for all destinations: partial

## CI pass state
- `CI_GREEN_VERIFIED`: not yet
- `CI_BLOCKED_EXTERNAL`: external acceptance only; build and test defects are actionable
- `CI_INCOMPLETE`: yes, pending Android token repair
