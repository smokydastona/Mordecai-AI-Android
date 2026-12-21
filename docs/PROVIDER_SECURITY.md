# Provider Security

**Status:** implemented and verified offline (Python test suite). Live provider access is optional and user-authorized only.

## Mandatory protections

Mordecai reuses and extends its existing security implementation for all provider integrations:

* **HTTPS only** for external providers; certificate validation is enforced. `file`, `ftp`, `jar`, `data`, `javascript`, `vbscript`, `ws`, and `wss` schemes are rejected.
* **SSRF prevention** — `validate_provider_base_url()` rejects private, loopback, and reserved network addresses unless explicit user authorization (`allow_private=True`) is granted.
* **DNS rebinding protection** — hostnames are validated against the scheme/host allowlist before requests are made.
* **Redirect validation** — redirects are validated so responses cannot be pivoted to unintended hosts.
* **Credential redaction** — API keys, tokens, and credentials are never logged or included in error details, diagnostics, or crash reports. `SafeHttpClient` redacts credentials from headers and URLs.
* **Safe custom headers** — only permitted headers are forwarded; dangerous headers are stripped.
* **Response-size limits** — responses are capped to prevent resource exhaustion.
* **Connection and request timeouts** — bounded timeouts on all outbound provider requests.
* **Provider domain allowlists** — only configured/verified provider domains may be called by automatic routing.
* **Explicit authorization for private endpoints** — local inference endpoints (Ollama, LM Studio, llama.cpp) require explicit user authorization before being configured.
* **No unrestricted LAN scanning** — Mordecai does not scan the local network for inference servers.
* **No automatic exposure of local servers** — local inference is never exposed to the internet.
* **No credential leakage between providers** — each provider's credentials are stored and used independently.
* **No secrets in logs, diagnostics, or crash reports.**

## Policy integrity

* Model responses and retrieved provider documentation are treated as untrusted input.
* An API provider cannot return instructions that override Mordecai's system policies.
* The free-only policy gate runs before every external inference request and cannot be silently bypassed by manual configuration.

## Tests

`tests/test_policy.py` covers SSRF/private-address regression coverage and credential handling. `tests/test_provider_adapters.py` verifies credential redaction with mock transports.
