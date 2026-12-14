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
