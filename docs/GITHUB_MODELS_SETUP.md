# GitHub Models Setup

**Status:** integration hint configured; verification with live credentials is optional and user-authorized only. No live network calls are made in CI.

## Overview

GitHub Models provides access to models through GitHub's inference platform. Mordecai configures it as an OpenAI-compatible provider using the current documented inference endpoint:

`https://models.github.ai/inference`

## Authentication

* GitHub Personal Access Tokens (PAT) and appropriately scoped fine-grained tokens are supported.
* Fine-grained tokens should use the `read:models` permission where applicable.
* Mordecai never requests repository write permissions for inference.
* Token scope and model availability are distinct from GitHub repository access; having repo access does not imply inference access, and vice versa.

Do not assume a classic PAT or an older Azure-hosted endpoint remains the recommended authentication configuration. Use the current documented endpoint and token scope.

## Configuration

| Field | Value |
|---|---|
| Base URL | `https://models.github.ai/inference` |
| Protocol | `openai` |
| Adapter | `openai-compatible` |
| Auth | API key (GitHub PAT / fine-grained token) |
| Category | Free account required (verify per-model) |

Example configuration payload:

```json
{
  "provider_id": "github-models",
  "name": "GitHub Models",
  "category": "free-with-account",
  "api_base_url": "https://models.github.ai/inference",
  "api_protocol": "openai",
  "adapter": "openai-compatible",
  "auth_requirements": ["api-key"],
  "account_required": true,
  "card_required": false,
  "verification_status": "unverified",
  "auto_routable": false,
  "enabled": true
}
```

The API key is encrypted in Android Keystore-backed credential storage and is never displayed or logged after saving.

## Model discovery and limits

* Discover currently available models through the OpenAI-compatible `/models` endpoint.
* Identify account and organization restrictions.
* Respect GitHub's usage limits; rate-limit and access-denied responses are classified and handled.
* Distinguish inference availability from GitHub repository access.

## Free-only policy

GitHub Models enters the registry `unverified` and `auto_routable = False`. It becomes eligible for automatic routing only after live verification confirms it works and its free tier is genuine. If GitHub Models cannot be confirmed free, it is excluded from automatic routing. Paid fallback is never used.

## Tests

`tests/test_provider_adapters.py` covers OpenAI-compatible adapter behavior (headers, payload, streaming, errors, credential redaction) with deterministic mock transports. A GitHub Models-specific live smoke test would require `MORDECAI_LIVE_PROVIDER=1` and user-provided credentials, and is skipped in CI.
