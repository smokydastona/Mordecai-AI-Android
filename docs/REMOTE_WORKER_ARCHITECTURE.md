# Remote Worker Architecture

## Current Status

Remote worker pairing and execution are **BLOCKED/NOT_IMPLEMENTED**. Existing remote client code must not be treated as an authenticated network worker until it has a server, pairing credential protocol, replay protection, and revocation lifecycle.

## Required Boundary

- Android and Linux runtime remain lightweight control planes.
- Workers receive only bounded task payloads and authorized repository/checkpoint paths.
- Pairing uses one-time credentials and explicit host approval.
- Transport is mutually authenticated and encrypted.
- Responses include task ID, event sequence, checkpoint SHA-256, logs, patches, and verification evidence.
- Revocation invalidates existing and replayed requests.
- Worker disconnect does not lose checkpoint state.

## Honest MVP

The first implemented worker should run through a loopback or private-network protocol with explicit allowlists. It should support submit, status, cancel, log streaming, checkpoint transfer, patch return, and evidence return. AndroidHarness exposes blocked tool statuses until that protocol exists.
