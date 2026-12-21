# LM Studio Local Inference Setup

LM Studio is a desktop application that runs open-weight models locally and exposes
them through an OpenAI-compatible chat-completions API. Mordecai can use LM Studio
as a local-inference provider through the OpenAI-compatible adapter. Because
inference runs entirely on the user's device, no external API quota is consumed and
no conversation content leaves the device.

## Status

- Adapter: OpenAI-compatible (`OpenAICompatibleAdapter` in `mordecai_core/provider_adapters.py`)
- Protocol: OpenAI (`api_protocol = "openai"`)
- Category: `local-inference` (free, self-hosted on the user's hardware)
- Default endpoint: `http://127.0.0.1:1234`
- Verification: Not pre-verified. The provider must pass a health check before it is
  eligible for automatic routing. LM Studio is registered as `unverified` and
  `auto_routable = False` until a live health check succeeds.

## Prerequisites

1. Install LM Studio on the device (Windows, macOS, or Linux).
2. Download and load at least one model in LM Studio.
3. Open LM Studio's "Local Server" panel and start the server. Note the host and port
   it listens on (default `127.0.0.1:1234`).
4. Confirm the server responds: `curl http://127.0.0.1:1234/v1/models` should return a
   JSON model list.

## Configure in Mordecai

Add LM Studio as a custom provider endpoint:

- Base URL: `http://127.0.0.1:1234` (or the host/port LM Studio reports)
- Protocol: `openai`
- Adapter: `openai-compatible`
- API key: not required by LM Studio's local server (leave empty)
- Model: the model ID currently loaded in LM Studio (from `/v1/models`)

Example configuration payload:

```json
{
  "provider_id": "lm-studio-local",
  "name": "LM Studio (local)",
  "category": "local-inference",
  "api_base_url": "http://127.0.0.1:1234",
  "api_protocol": "openai",
  "adapter": "openai-compatible",
  "auth_requirements": [],
  "account_required": false,
  "card_required": false,
  "verification_status": "unverified",
  "auto_routable": false,
  "enabled": true
}
```

## Security

- LM Studio endpoints are private/loopback addresses (`127.0.0.1`, `localhost`).
  Mordecai rejects private-network provider URLs by default; adding an LM Studio
  endpoint requires explicit user authorization (`allow_private=True`).
- Never expose the LM Studio local server to the internet, and never configure a
  public-facing URL as a "local" provider.
- No credentials are stored for LM Studio's local server because it does not require
  an API key. If a future LM Studio version adds authentication, the key is encrypted
  with Android Keystore-backed storage like all other provider credentials.
- Local inference is optional. A local-only mode can be enabled to prevent Mordecai
  from routing any request to external providers.

## Verification

Before LM Studio appears in automatic routing:

1. Run a provider health check (`OpenAICompatibleAdapter.health()`), which sends a
   minimal single-token completion to `http://127.0.0.1:1234/v1/chat/completions`.
2. Confirm `verification_status` becomes `verified` and `health_status` becomes
   `healthy`.
3. Only then set `auto_routable = true` (and only if the user wants LM Studio in the
   automatic-routing pool).

A failed health check leaves the provider `unverified` / `unhealthy`; it is never
silently selected.

## Limitations

- Inference speed and context handling depend on the device's CPU/GPU and available
  RAM. A phone with limited memory should not be assigned workloads that exceed its
  measured capability (see Hive readiness / hardware headroom checks).
- The model must be loaded in LM Studio's local server before Mordecai can use it.
  If the model is unloaded, requests fail with `model-unavailable`.
- LM Studio is not guaranteed to remain free; its license and pricing are controlled
  by its vendor. Treat free status as a claim to be re-verified periodically, not a
  permanent guarantee.

## Source provenance

This integration is documented by Mordecai, not by LM Studio's vendor. The
OpenAI-compatible endpoint contract is implemented by Mordecai; LM Studio's actual
behavior must be confirmed by the verification engine before use.
