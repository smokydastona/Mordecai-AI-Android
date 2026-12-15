# Cross-Repository Integration Analysis

## Agentic ecosystem and Maarifa integration (2026-12-15)

The source snapshots of `tech-anupam/awesome-agentic-ecosystem` and
`BrianBett125/Maarifa` were reviewed. Mordecai now applies policy-compatible
machine-catalog and supply-chain principles:

- `/api/engineering/catalogue` supports bounded local text/category/disposition/
  license/Android/offline filtering without live discovery or installation;
- `SkillRegistry` rejects skill bodies/descriptions that exceed fail-closed
  bounds or contain null bytes, policy-bypass, secret-exfiltration,
  destructive-command or prompt-injection patterns;
- dynamic dashboard values use HTML escaping rather than interpolating
  untrusted API strings directly;
- `X-Mordecai-Request-ID` is accepted only when bounded and normalized,
  preserving request-ID correlation without using it as identity or policy
  authority.

Maarifa's implementation evidence and catalog patterns informed state,
audit, normalization, eval, focus, and rendering boundaries. Its Django/
PostgreSQL/Redis/Celery/HTRPC stack, browser-private drafts, PWA/offline
claims, hosted-provider roadmap, vector-RAG placeholders and agent
tool-execution design were not adopted.

## Nine-repository policy-compatible integration (2026-12-15)

The current source snapshots of `driftframestudios/code-to-score`,
`wasrecordrecorder/omni-harness`, `bhekanik/botroom`,
`Pedrolustosa/IdentityHub`, `c9r/githost`, `Naysrania18/callcue`,
`mvrxapp/aecs`, `perscopez/perskop-showcase`, and
`VinceBono/manufacturing-ai-copilot` were reviewed for independently
implementable primitives. Mordecai now includes:

- deterministic, scope/category/applicability-filtered retrieval with
  immutable document IDs, source/revision/digests, matched evidence and
  typed zero-evidence abstention;
- scoped API-key secrets returned once and stored only as SHA-256 hashes,
  temporary grants, secret-redacting audit events and durable API-key state;
- bounded email octet parsing, quote cleanup, thread hints, UTC dates,
  exact-content digests, MIME/code-point limits and untrusted-content warnings;
- explicit-file Git staging, workspace containment, expected-HEAD checks,
  provenance trailers and push-disabled-by-default policy; unrestricted
  force push and arbitrary repository hooks are not adopted;
- durable action approvals persisted with argument, session, device, lease,
  tool and expiry state;
- foreground voice session defaults and `auto_execute=false` defaults.

The integration exposes `/api/retrieval/search`,
`/api/email/normalize`, `/api/identity/api-keys`, and
`/api/git/policy-commit`. It does not claim AECS conformance, live identity
provider acceptance, live Git server policy, live voice capture consent,
email sending, transcript action execution, or manufacturing operational
authority. CallCue meeting assistance and hidden/system-audio behavior,
OmniHarness broad role control, Botroom unrestricted computer takeover,
plaintext upstream credentials, and fictional manufacturing instructions
remain explicitly excluded.

## Upstream sandbox review in progress (2026-12-15)

The public OpenSandbox and agent-infra/sandbox project descriptions were
reviewed as sandbox design references. No upstream source has been copied,
installed or integrated. The agent-infra example documents a container
deployment with optional API-key protection; Mordecai does not adopt its
container, exposed services or reduced seccomp configuration.

Comparison with Mordecai's existing runner found two reporting errors:
`unshare` alone was counted as an available execution backend, and bubblewrap
was advertised as providing process isolation despite lacking a PID namespace.
Status now reflects the implemented backend selection and configured namespace.
These changes do not demonstrate live kernel isolation on Android or Linux.
The requested line-by-line review of all supplied projects is not complete.

### ReverserAI

The 14 Python source paths in `mrphrazer/reverser_ai` on `main` were read.
The project offers Binary Ninja integration and local-model function-name
suggestions using decompiled code and call/string context. Its model setup
downloads weights automatically and its plugin can rename functions; neither
behavior was adopted. Mordecai instead provides an independently implemented,
read-only, bounded Smali method-context view through its own API and
diagnostics tool. This does not provide inference, binary decompilation, or
the upstream plugin's function renaming. No upstream source was copied.

### BOARDVIEW AI PRO release repository

The public tree at `8b05a666e778303f2780b4ae17c9964c5f4c0beb` contains
documentation and license notices, but no application source. Its Windows
board-repair binaries and domain-specific UI are not integrated. Source
availability and separate third-party content terms cannot be inferred from
the root MIT notice.

### Smart-FAQ review in progress

Selected backend retrieval and repository files from `HariN999/Smart-FAQ`
were reviewed; the full source review is not complete. Its project-scoped
retrieval highlighted that Mordecai's knowledge store incorrectly deduplicated
the same content across projects. Mordecai now isolates deduplication and
explicit project filters while retaining compatibility with legacy records.
Results also expose matched query tokens alongside the existing scores; the
hashed-vector score is not model-based semantic confidence. This does not add
Smart-FAQ's model, MongoDB, web UI, or upstream source.

### js-reverse-mcp file access review in progress

The `LocalFileAccess.ts` file from tree
`bf7dc506e8743ba1ec5bd3325c91818b9192e40e` was reviewed; the remaining
repository has not been reviewed line by line. Its resolved-root checks
highlighted that decoded APK search and metadata reads did not reject
out-of-project file targets. They now fail explicitly on such targets and
report read errors; metadata input is bounded. These checks do not provide
race-free confinement against concurrent path replacement. No browser, MCP
server, or upstream source was imported.

### reverse-skill APK review in progress

The APK skill, security checklist, manifest summary script, and two decode
scripts from tree `b972ad0e90f26d8f044828f004da22a4a585da12` were reviewed;
the remaining repository has not been reviewed line by line. Mordecai now
independently summarizes decoded manifest package, declared permissions,
components, launcher filters, and selected raw attributes in the existing APK
inspection report. Input is capped at 256 KiB; permissions and components
are each capped at 200 returned entries, with totals and truncation flags.
Malformed XML, unsupported declarations, and out-of-project manifest targets
are reported explicitly. Values are declarations, not conclusions about
effective export, installation, exploitability, or runtime behavior.
No upstream source, automatic tool download, injection, or installation was
adopted. This does not establish race-free filesystem confinement.

### OpenSkydive voice review in progress

The README and `ContinuousTurns.swift`, `DesktopPolicy.swift`, and
`SessionExecutor.swift` from tree `78472bb8779bcb7a7cbf5738e3c4cb1a6c172303`
were reviewed; the rest of the project remains unreviewed. Its per-turn
invalidation pattern highlighted delayed recognition callbacks in Mordecai.
Command recognizers now reject callbacks after stop, completion, or replacement;
wake recognizers reject callbacks after stop or replacement and deliver at most
one wake per recognition cycle. Wake recognition reuses an Android recognizer
across cycles, so this is not a guarantee against callbacks delayed between
cycles of the same recognizer. These changes do not cancel already submitted
backend requests or demonstrate device behavior. No upstream source or
desktop-control capability was imported.

Scan of all public `smokydastona` repositories (23 repos) for components,
patterns, and code relevant to Mordecai. Data collected via web (GitHub
API quota exhausted during the original session).

## Ranked integration candidates

### 1. Kenpi (Python, MIT) — HIGH relevance
Kenwood DMX5710S control gateway for the 70mai A810 Lite dashcam.

**Relevant patterns to adopt into Mordecai:**
- **Evidence gates** — "No endpoint/port/auth flow is considered
  supported until observed and reproduced on target hardware."
  Mordecai should apply the same rule to provider/voice claims.
- **Loopback-only read-only status API** + bounded HTTP handlers —
  matches Mordecai's localhost backend posture; Kenpi adds IPv6
  loopback handling and cancellation-safe service coordination.
- **Serialized, evidence-gated camera command policy with fail-safe**
  ("failure must not send repeated or unsafe commands") — directly
  applicable to Mordecai tool execution: idempotency + no-retry-on-
  failure for device-control tools.
- **Freshness-aware status displays** — Mordecai dashboard should
  timestamp provider/device state and mark stale data.
- **Host health reporting** (memory, storage, thermal, non-loopback
  network state/traffic) — port into Mordecai diagnostics endpoint.
- **Android companion** read-only diagnostic client pattern.

License: MIT. Port patterns and (with attribution) code where useful.

### 2. adaptive-ai-federation-logs (data, no license stated)
Privacy-safe observability archive: `rounds/round-NNNNNN.json`,
`uploads/YYYY-MM-DD.jsonl`, `episodes/`, `aggregates/`, `status/latest.json`.

**Adopt:** append-only JSONL observability archive with daily rotation
and a `latest.json` status snapshot for Mordecai audit/telemetry.
Privacy rule (no UUIDs/names/IPs in logs) matches Mordecai's redaction
needs.

### 3. Adaptive-Minecraft-Mob-Ai (Java, MIT)
Federated Double-DQN mob AI with Cloudflare Worker sync.

**Adopt patterns only** (Java/ML stack not portable):
- Graceful offline mode when federation network is unavailable —
  Mordecai local-first rule.
- Persisted episodic memory + bounded pools — informs Mordecai
  memory retention design.
- Honest status taxonomy (experimental/unverified convergence).

### 4. S-NDB-UND / SÖNDBÖUND (Python, MIT)
Game-audio generator: prompt→SFX, deterministic seeds, best-of-N + QA
selection, local-first Ollama helper.

**Adopt:** best-of-N + QA scoring pattern for Mordecai voice/model
candidate selection; deterministic-seed reproducibility for tests.

### 5. gardening (Python, research pipeline)
Source-led research with `SOURCE_SHA256SUMS.txt`, claims verification,
research-evidence relay, audit reports.

**Adopt:** research provenance discipline — content hashes, source
audits, claims registers — into Mordecai's web-research subsystem
(`docs/` Phase 4). The pattern (verify → hash → register → cite) is
exactly what Mordecai's research pipeline needs.

### 6. minecraft_telemetery (Java)
Bass-shaker telemetry with bounded loopback WebSocket output.

**Adopt pattern:** bounded local telemetry channel for Mordecai
Android-shell ↔ backend event streaming (already partially present
via EventBus; keep it loopback-bounded).

### 7. PLU-Code-Book (Python, in workspace)
Till-binder generation with image manifests, SHA256 sidecars, approval
gates, supersession records.

**Adopt:** asset-manifest + hash + approval-gate pattern already
mirrored in Mordecai `local_models.py` (`ManagedModelAsset.sha256`,
`requires_operator_approval`). Keep in sync.

## Low / no relevance (documented, not ported)
- `convert-stl` (GPLv2 fork) — file conversion; skip.
- `joycon-to-keyboard` — input mapping toy; skip for core, maybe
  accessibility-input inspiration later.
- `Solar-LORA-Greenhouse-Automation` (C++) — LoRa telemetry patterns
  potentially relevant to future remote-sensor device intel; defer.
- Minecraft mod repos (`KR-MBLEG-RD`, `Runa-Waystones*`,
  `dead-structures`, `Hydraulic-Phlodgate*`, `PlayerSync-Plus`) —
  domain-specific; no direct Mordecai code reuse.
- `cm6206-dual_input_bass-shaker`, `dual-cm6206-driver` — audio
  hardware drivers; not relevant to an Android assistant core.
- `temp-contest` — unclear/ephemeral; skip.

## Additional repository integration audit (2026-12-13)

### repo2graph — MIT, direct engineering reuse
- **Reusable:** reverse-dependency blast-radius closure, edge confidence labels, cited source blocks, hard context caps and explicit known-failure boundaries.
- **Integrated:** `RepoIndex.blast_radius()` returns bounded, cited heuristic edges; `select_context()` now returns `[cite:path:start-end]` provenance; API and MCP blast-radius tools expose the same live repository index.
- **Excluded:** dense-model retrieval, external RAG upload paths and benchmark claims not reproduced by Mordecai.

### proofbench — MIT, direct pattern reuse
- **Reusable:** server-computed evidence gates, stop-switch semantics, git shield concepts, and separating observed facts from unknowns.
- **Integrated:** global engineering stop switch with persistent state, task/loop fail-close checks, bounded sandbox/process control and cited repository context. The existing workflow commit gate requires executed evidence and separate verifier roles.
- **Excluded:** copying proofbench's standalone MCP/skill runtime; running test commands without Mordecai authorization; staging unreviewed network, git or tracker mutations.

### OpenBot — PolyForm Noncommercial, design reference only
- **Reusable as concepts:** per-agent workspaces, pause/resume/cancel queues, crash-safe event history, explicit team delegation and bounded browser/remote transport boundaries.
- **Excluded:** source incorporation and commercial use; unrestricted provider execution outside Mordecai policy; Electron, credential, remote-desktop or host-access payloads.

### ZilongAI Assistant — closed source, no implementation reuse
- **Reusable:** checksum verification and opt-in provider takeover as integrity/policy concepts.
- **Excluded:** closed-source binaries, paid card activation, credential/provider takeover implementation and proprietary knowledge-base/runtime code.

## Action items folded into roadmap
1. Adopt Kenpi evidence-gate language in Mordecai provider/voice docs.
2. Add host-health (memory/storage/thermal/network) to diagnostics.
3. Add JSONL observability archive export alongside StateStore.
4. Apply gardening-style provenance (hash + register + cite) to the
   research pipeline when implemented.
5. Keep PLU-Code-Book manifest pattern aligned with local_models.
