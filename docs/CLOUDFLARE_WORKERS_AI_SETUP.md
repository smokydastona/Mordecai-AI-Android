# Cloudflare Workers AI Setup

**Status:** integration hint configured with corrected endpoint; verification with live credentials is optional and user-authorized only. Cloudflare integration remains optional and is not a mandatory Mordecai infrastructure dependency.

## Overview

Mordecai supports Cloudflare Workers AI through its OpenAI-compatible chat-completions endpoint. The corrected base URL is:

`https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1`

## Authentication

* Cloudflare account ID.
* Cloudflare API token.

## Configuration

Build the base URL with `cloudflare_workers_ai_base_url(account_id)` from `mordecai_core/provider_integrations.py`:

```python
from mordecai_core.provider_integrations import cloudflare_workers_ai_base_url
base_url = cloudflare_workers_ai_base_url("YOUR_ACCOUNT_ID")
# -> https://api.cloudflare.com/client/v4/accounts/YOUR_ACCOUNT_ID/ai/v1
```

| Field | Value |
|---|---|
| Base URL | `https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1` |
| Protocol | `openai` |
| Adapter | `openai-compatible` |
| Auth | API token (Authorization: Bearer) + account ID in URL |
| Category | Free renewable quota (verify per-model) |

Example configuration payload:

```json
{
  "provider_id": "cloudflare-workers-ai",
  "name": "Cloudflare Workers AI",
  "category": "free-renewable-quota",
  "api_base_url": "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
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

Replace `{account_id}` with the actual Cloudflare account ID.

## Free allocation and hard free-usage boundary

The free allocation is documented as 10,000 Neurons per day. Mordecai implements a hard free-usage boundary:

* Never automatically upgrade a Cloudflare account.
* Never activate a paid plan.
* Never purchase credits.
* Never invoke a model requiring paid billing.
* If a model is not confirmed free, exclude it from automatic routing.

Free model identification, Neuron usage tracking, daily quota tracking, usage reset times, account and model eligibility, and authentication testing are all part of verification before a model enters the routable pool.

## Model discovery

* Discover available models and identify which are free.
* Verify each model's free status before routing; dynamic availability must be confirmed live.

## Tests

`tests/test_provider_adapters.py` covers OpenAI-compatible adapter behavior (headers, payload, streaming, errors, credential redaction) with deterministic mock transports. Cloudflare-specific live verification requires `MORDECAI_LIVE_PROVIDER=1` and user-provided credentials, and is skipped in CI.
