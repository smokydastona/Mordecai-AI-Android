# Mordecai Release Acceptance

> Historical pre-reconciliation snapshot. The test counts and current-evidence
> descriptions below refer to an earlier dirty tree, not the reconciled tree.
> The NOT RELEASE READY decision still applies until the live gates are met.

**Baseline:** `90d1ecf4132639057de7e1ccc228297c17b3d5ea` (`main`)

**Fetched `origin/main`:** same SHA

**Decision:** **NOT RELEASE READY**

`PASS` requires executed evidence at the listed level. `BLOCKED` means the capability or required acceptance environment is unavailable; it does not mean the feature passed. `PARTIAL` is software evidence only. Historical emulator evidence is identified as such and cannot replace current release-run evidence.

## Mandatory gates

| Gate | State | Acceptance evidence required | Current evidence / blocker |
|---|---|---|---|
| Backend regression | PASS (SOFTWARE) | Current full pytest command exits 0; report counts and skips | `.venv\Scripts\python.exe -m pytest -q`: exit 0, 408 passed, 1 skipped, 1 warning (113.31s) |
| Documentation synchronization | PASS (WORKTREE COVERAGE) | CI gate checks implementation and process diff plus required docs | `python scripts/check_docs_sync.py` passed committed diff; manual `validate_docs_sync()` coverage passed for 69 changed/untracked paths |
| Android software build/tests | PARTIAL | Fresh JVM test execution, APK build, package identity, artifacts | Gradle command exited 0, tasks up-to-date; SDK XML-v4 warning; no fresh test execution in this invocation |
| Android supported-device matrix | BLOCKED | Interactive acceptance on declared phones/ABIs/API levels; background/process-death/restart and storage evidence | `adb devices` returned no attached device. Earlier API 35 emulator results are specific historical flows only. |
| Baseline non-root mode | PARTIAL | Fresh install and full onboarding/coding/recovery without Termux, PC, or root | Software surfaces exist; full journey not evidenced |
| Managed Linux/app runtime | BLOCKED | Verified runtime artifact, install/update/recovery, actual toolchain and resource reporting on device | No validated packaged Android-compatible runtime accepted |
| Interactive terminal | BLOCKED | Real PTY shell, REPL/TUI, streams, control keys, background jobs, session restoration and cleanup | Current Compose-scoped session is not durable process acceptance |
| Coding task lifecycle | PARTIAL (SOFTWARE) | Persisted successful command evidence, verifier approval, rejection tests, restart-safe completion | Completion now requires persisted task-linked successful evidence and evidence-bound verifier approval; restart-safe recovery and independent verifier execution remain unaccepted |
| Self-improvement path containment | PASS (SOFTWARE) | Reject traversal/absolute/symlink escape; blocked requests must not read outside files; apply and rollback revalidate paths | Focused self-improvement/sandbox/policy/API suite: 91 passed; full suite: 408 passed, 1 skipped; strong-backend acceptance remains blocked |
| Self-improvement test isolation | BLOCKED (FAIL-CLOSED SOFTWARE GUARD VERIFIED) | Execute candidate tests only within an independently verified strong sandbox; prove network/filesystem/process restrictions | Candidate tests route through `require_strong_isolation`; Windows restricted and current bubblewrap/nsjail configurations are denied as strong because readable host files are not confined. No verified strong backend is available here. |
| Independent coding verifier | BLOCKED | Separate process/provider identity; read-only verifier; independent test/review report | Role labels/profiles alone do not prove independence |
| Real local model inference | BLOCKED | Model-specific runtime/profile, actual prompted inference, latency/errors/cancellation, device resource capture | Rule-based fallback is not model inference |
| Authorized cloud inference | BLOCKED | Explicit user authorization, actual provider request/tool call, redacted request evidence, retry/rate-limit result | No live provider acceptance was run |
| Tool registry coverage | PARTIAL | Every advertised tool has live handler, strict schemas, auth, audit, timeout/output/cancel and error tests | Registry has typed contracts and filtering; required tool families are incomplete |
| Repository intelligence | PARTIAL | Parser capability matrix and fixture-backed symbol/import/reverse-dependency/impact/deletion behavior | Python AST plus heuristic extractors and best-effort import resolution |
| Remote workers | BLOCKED | Two real devices, authenticated TLS/mTLS, pairing, scoped task, cancellation, replay rejection and revocation | Software protocol exists; no two-machine evidence |
| Signed update verification | BLOCKED | Trusted production keys, signed metadata, APK digest/cert/package/version validation, negative cases | v1 signature/digest/certificate components exist; production key/assets/current device acceptance unavailable |
| Update installation/recovery | BLOCKED | PackageInstaller user confirmation/completion, interrupted install detection, recovery download and data preservation | Not exercised on a current attached device |
| Stable/beta/nightly channels | BLOCKED | Signed channel metadata, stable default, explicit prerelease enablement and channel-specific discovery | Current client queries stable latest only |
| Production release pipeline | BLOCKED | Tests/static checks, signed release, package/certificate verification, independent manifest signature check, immutable publication and provenance | Release workflow source exists; no production signing secrets or executed release evidence |
| AndroidHarness plugin | PARTIAL | Preserve `mordecai-diagnostics`; manifest/MCP lifecycle checks plus actual manager acceptance when host permits | CI software checks exist; upstream manager inspect/install acceptance is intentionally blocked |
| Accessibility/responsive workstation | BLOCKED | 320dp, phone/tablet, text scaling, TalkBack labels, reduced motion and flow completion | Prior API 35 screenshots cover limited historical UI state only |
| Security/integrity review | PARTIAL | Review sandbox/network/git/Android/self-improvement boundaries after changes; host-specific acceptance | Code controls observed; real isolation and live-device boundaries unverified |

## Release-blocking risks

1. Independent verifier execution and end-to-end live task acceptance remain unverified.
2. Interactive terminal process lifetime, PTY completeness, and recovery are unaccepted.
3. Runtime and real local/cloud inference are unverified.
4. Independent verifier identity is not proven.
5. Current updater metadata/channel/release pipeline is narrower than the requested contract.
6. No current device, two-machine environment, production signing secrets, or live AndroidHarness approval was available in this audit.

## Evidence rules

- Record exact command, exit code, counts, relevant artifact path/hash, environment, and failure/skip reason.
- `BUILD SUCCESSFUL`, manifest presence, provider registration, mocked tests, or screenshots alone do not prove runtime acceptance.
- Never merge historical, software-only, and live acceptance results into a single PASS.
- Any critical gate that cannot be executed remains `BLOCKED`; do not bypass by weakening the requirement or fabricating upstream/host acceptance.
