# Mordecai Onboarding Experience

## First-Launch Journey

1. Display a clear Mordecai identity and plain-language purpose.
2. Explain the three setup steps.
3. Let the user choose Standard Mode or Full Installation.
4. Explain architecture/storage/full-runtime availability when relevant.
5. Offer the optional root/device assessment.
6. Persist setup completion and enter the main workspace.
7. Direct the user to Chat or Coding Workspace for the first task.

## Operating Modes

### Standard Mode

- Uses the Android interface with an existing local Mordecai server or supported provider.
- Requires no silent full-runtime installation.
- Provides repository, terminal, pairing and UI capabilities supported by the device and backend.

### Full Installation

- Requires a verified app-managed runtime package.
- Must disclose architecture, available storage and known limitations.
- Must remain unavailable until real compatible runtime and checksum/signature evidence exists.
- Must not imply Termux/root is required for baseline Standard Mode.

## Optional Permissions

- Permission purpose must be explained before Android prompts.
- Microphone and notification access remain optional.
- No permission is presented as mandatory for baseline setup.
- Device assessment is non-destructive and must not unlock, flash or install by itself.

## Recovery

- If no backend is reachable, preserve setup completion and show backend status/recovery.
- If provider credentials are invalid or the model is unavailable, retain the entered configuration and provide a test/retry path.
- If setup is interrupted, reopening the app must resume or continue from the workspace without repeating completed setup.
- Returning users must not be trapped in onboarding.

## First Useful Task

The preferred first task is a short chat prompt or code explanation. The UI should show a real response and then offer a follow-up action. Chat currently works with the rule-based backend and provider identification; live cloud/local inference remains external evidence.

## Current Implementation Assessment — 2026-12-14

The current Compose onboarding screen shows Mordecai's name/purpose, a three-step summary, Standard and Full Installation choices, architecture/storage values, the explicit blocked-runtime disclosure, and an optional non-destructive root-assessment switch. Completion is persisted in `mordecai-shell-prefs`; returning users bypass the welcome screen.

The actual journey is shorter than this specification: selecting a mode and pressing Continue completes onboarding. Provider credentials and model fields are available later in the native Settings activity, but onboarding has no provider choice, model selection, connection test, permission walkthrough, or first-task action. Full Installation is disclosed as blocked, but selecting that option does not install a runtime. These are source-review findings only; none of these states was operated in the latest emulator run.

**2026-12-14 acceptance:** onboarding UX was **NOT TESTED** on that worktree pass. Before claiming first-use completion, add the guided steps and verify no-provider, invalid-credential, unavailable-server/model, interrupted-setup, and returning-user recovery paths.

### Standalone retry — 2026-12-15

On the initial retry APK, a fresh Standard Mode setup reached Home with the backend unavailable. After fixing welcome contrast and status-bar insets, the rebuilt APK was reinstalled and launched from cleared app data. Its initial welcome viewport is visually legible in `artifacts/api35-onboarding-20261215.png`; the rebuilt flow was not scrolled or completed. Provider setup, connection testing, a meaningful first task, interruption and recovery remain unverified.
