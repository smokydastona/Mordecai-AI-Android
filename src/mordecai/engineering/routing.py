"""Phase 4 -- model independence: provider profiles, health, routing.

Hard rules (from the mission):
* Never silently select a paid provider. Paid profiles are excluded
  unless the caller passes ``allow_paid=True`` explicitly (and the
  decision is recorded).
* Local/offline first when ``prefer_local``; capability filters
  (streaming/vision/tool-calling/context) are hard constraints.
* Health is data: an ``unhealthy``/``unknown``-too-old provider is skipped
  in favour of fallback order unless it is the only candidate.
* Routing decisions are pure/testable offline. Live execution
  (``probe_provider``/``chat_completion``/``execute_with_fallback``) uses
  stdlib HTTP behind an injectable transport, classifies every failure,
  retries only transient classes with bounded backoff, and refuses
  paid execution unless ``allow_paid`` is explicit.
"""
from __future__ import annotations

import json
import ipaddress
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import urlparse


@dataclass(frozen=True)
class ProviderProfile:
    name: str
    kind: str  # rule-based|local-llama|ollama|openai-compatible|hosted
    base_url: str = ""
    model: str = ""
    local: bool = False
    paid: bool = False
    offline_capable: bool = False
    streaming: bool = False
    vision: bool = False
    tool_calling: bool = False
    max_context: int = 8192
    cost_tier: int = 0  # 0 free/local, 1 hosted-metered
    notes: str = ""
    custom_headers: dict[str, str] = field(default_factory=dict)
    proxy_url: str = ""

    def to_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass(frozen=True)
class ProviderCapabilityContract:
    provider: str
    model: str
    source: str
    measured: bool
    tool_calling: bool
    streaming: bool
    vision: bool
    max_context: int
    offline_capable: bool
    paid: bool

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def provider_capability_contract(profile: ProviderProfile, *, measured: bool = False,
                                 source: str = "declared") -> ProviderCapabilityContract:
    return ProviderCapabilityContract(
        provider=profile.name,
        model=profile.model,
        source=source,
        measured=bool(measured),
        tool_calling=profile.tool_calling,
        streaming=profile.streaming,
        vision=profile.vision,
        max_context=profile.max_context,
        offline_capable=profile.offline_capable,
        paid=profile.paid,
    )


@dataclass(frozen=True)
class RoutingRequirements:
    requires_streaming: bool = False
    requires_vision: bool = False
    requires_tool_calling: bool = False
    min_context_window: int = 0
    prefer_local: bool = False
    offline_only: bool = False
    allow_paid: bool = False


@dataclass
class HealthRecord:
    provider: str
    status: str  # healthy|unhealthy|unknown
    latency_ms: float | None = None
    checked_at: float = field(default_factory=time.time)
    detail: str = ""

    def is_fresh(self, max_age_s: float = 300.0, now: float | None = None) -> bool:
        return (now or time.time()) - self.checked_at <= max_age_s


def rule_based_profile() -> ProviderProfile:
    return ProviderProfile(name="rule-based", kind="rule-based", local=True,
                           offline_capable=True, max_context=128000,
                           notes="Deterministic local fallback; no model weights needed")


def ollama_profile(base_url: str = "http://127.0.0.1:11434", model: str = "") -> ProviderProfile:
    return ProviderProfile(name="ollama", kind="ollama", base_url=base_url.rstrip("/"),
                           model=model, local=True, offline_capable=True,
                           streaming=True, tool_calling=True, max_context=32768,
                           notes="Local Ollama server (Linux host or powerful phone)")


def llama_cpp_profile(base_url: str = "http://127.0.0.1:8080", model: str = "") -> ProviderProfile:
    return ProviderProfile(name="llama.cpp", kind="local-llama", base_url=base_url.rstrip("/"),
                           model=model, local=True, offline_capable=True,
                           streaming=True, max_context=32768,
                           notes="llama-server; quantized GGUF on CPU-class hardware")


def openai_compatible_profile(name: str = "openai-compatible", base_url: str = "",
                              model: str = "", *, local: bool = False,
                              paid: bool = False, streaming: bool = False,
                              tool_calling: bool = False, vision: bool = False) -> ProviderProfile:
    """Any OpenAI-compatible endpoint. ``paid`` must be declared honestly."""
    return ProviderProfile(
        name=name, kind="openai-compatible", base_url=base_url.rstrip("/"), model=model,
        local=local, paid=paid, offline_capable=local, streaming=streaming,
        tool_calling=tool_calling, vision=vision, max_context=128000, cost_tier=1 if paid else 0,
        notes="User-configured endpoint; paid endpoints require explicit opt-in")


def hosted_profile(name: str, model: str = "") -> ProviderProfile:
    """Hosted free-tier candidate. Paid unless proven otherwise - treat as paid."""
    return ProviderProfile(name=name, kind="hosted", model=model, local=False, paid=True,
                           offline_capable=False, streaming=True, tool_calling=True,
                           max_context=128000, cost_tier=1,
                           notes="Hosted endpoint; excluded unless allow_paid=True")


def parse_models_payload(payload: dict) -> list[str]:
    """Parse an OpenAI-compatible ``GET /v1/models`` (or Ollama) payload."""
    ids: list[str] = []
    if isinstance(payload, dict):
        for entry in payload.get("data") or payload.get("models") or []:
            if isinstance(entry, dict) and entry.get("id"):
                ids.append(str(entry["id"]))
            elif isinstance(entry, dict) and entry.get("name"):
                ids.append(str(entry["name"]))
            elif isinstance(entry, str):
                ids.append(entry)
    return ids


def device_can_run_model(model_size_gb: float, context_tokens: int,
                         total_ram_gb: float | None,
                         bytes_per_param: float = 0.6) -> dict:
    """Rough resource-aware fit check -- a catalogue entry is NOT proof it runs.

    Estimates quantized weight memory + KV cache headroom. Caller must still
    benchmark tokens/sec, thermals and battery on the real device.
    """
    if total_ram_gb is None or total_ram_gb <= 0:
        return {"fits": False, "reason": "unknown RAM; benchmark on device first",
                "estimated_gb": round(model_size_gb + context_tokens * 0.0002, 3)}
    overhead = 1.0  # runtime/OS headroom, GB
    estimated = model_size_gb + context_tokens * 0.0002 + overhead
    # Leave at least 35% of RAM free for OS + Mordecai itself.
    return {"fits": estimated <= total_ram_gb * 0.65,
            "estimated_gb": round(estimated, 3),
            "budget_gb": round(total_ram_gb * 0.65, 3),
            "bytes_per_param_assumed": bytes_per_param,
            "reason": "estimate only - benchmark tok/s, thermals, battery on device"}


@dataclass
class RoutingDecision:
    provider: str
    reason: str
    considered: list[dict] = field(default_factory=list)
    allow_paid: bool = False


class ModelRouter:
    def __init__(self, profiles: list[ProviderProfile]) -> None:
        self.profiles = list(profiles)
        self.health: dict[str, HealthRecord] = {}
        self.decisions: list[RoutingDecision] = []

    def record_health(self, record: HealthRecord) -> None:
        self.health[record.provider] = record

    def _eligible(self, p: ProviderProfile, req: RoutingRequirements) -> tuple[bool, str]:
        if p.paid and not req.allow_paid:
            return False, "paid provider excluded (allow_paid not set)"
        if req.offline_only and not p.offline_capable:
            return False, "offline_only unsatisfiable"
        if req.requires_streaming and not p.streaming:
            return False, "no streaming"
        if req.requires_vision and not p.vision:
            return False, "no vision"
        if req.requires_tool_calling and not p.tool_calling:
            return False, "no tool calling"
        if p.max_context < req.min_context_window:
            return False, f"context {p.max_context} < required {req.min_context_window}"
        h = self.health.get(p.name)
        if h is not None and h.status == "unhealthy" and h.is_fresh():
            return False, "provider health: unhealthy (fresh check)"
        return True, "eligible"

    def _rank(self, p: ProviderProfile, req: RoutingRequirements) -> tuple:
        h = self.health.get(p.name)
        fresh_healthy = h is not None and h.status == "healthy" and h.is_fresh()
        return (
            int(req.prefer_local and p.local),
            int(fresh_healthy),
            int(p.tool_calling),
            -p.cost_tier,
            p.max_context,
        )

    def choose(self, req: RoutingRequirements | None = None) -> RoutingDecision:
        req = req or RoutingRequirements()
        considered: list[dict] = []
        candidates: list[ProviderProfile] = []
        for p in self.profiles:
            ok, why = self._eligible(p, req)
            considered.append({"provider": p.name, "eligible": ok, "reason": why,
                               "local": p.local, "paid": p.paid})
            if ok:
                candidates.append(p)
        if not candidates:
            # Last-resort: deterministic local rule-based engine if registered,
            # else a clear error -- never a silent paid fallback.
            decision = RoutingDecision(
                provider="", allow_paid=req.allow_paid,
                reason="no eligible provider (paid providers are never silently selected)",
                considered=considered)
            self.decisions.append(decision)
            self.decisions = self.decisions[-100:]
            raise LookupError(decision.reason)
        chosen = max(candidates, key=lambda p: self._rank(p, req))
        decision = RoutingDecision(
            provider=chosen.name, allow_paid=req.allow_paid,
            reason=(f"prefer_local={req.prefer_local} local={chosen.local} "
                    f"paid={chosen.paid} context={chosen.max_context}"),
            considered=considered)
        self.decisions.append(decision)
        self.decisions = self.decisions[-100:]
        return decision

    def fallback_order(self, req: RoutingRequirements | None = None) -> list[str]:
        req = req or RoutingRequirements()
        ok = [p for p in self.profiles if self._eligible(p, req)[0]]
        ok.sort(key=lambda p: self._rank(p, req), reverse=True)
        return [p.name for p in ok]

    def probe_all(self, transport: Callable | None = None,
                  timeout_s: float = 5.0) -> list[HealthRecord]:
        """Real health probes for every profile; results recorded + returned."""
        records = []
        for p in self.profiles:
            rec = probe_provider(p, transport=transport, timeout_s=timeout_s)
            self.record_health(rec)
            records.append(rec)
        return records

    def execute_with_fallback(self, req: RoutingRequirements | None = None,
                              *, messages: list[dict] | None = None,
                              api_keys: dict[str, str] | None = None,
                              transport: Callable | None = None,
                              timeout_s: float = 30.0, max_retries: int = 2,
                              sleep: Callable | None = None) -> tuple[str, str, list[dict]]:
        """Try eligible providers in fallback order with a real HTTP call.

        Returns (provider, content, failures). Paid providers are reached
        only when ``req.allow_paid`` (via fallback_order eligibility);
        failures are classified and reported, never silently swallowed.
        The local rule-based profile has no HTTP transport and is skipped
        with a recorded reason (the runtime's RuleBasedProvider handles it).
        """
        req = req or RoutingRequirements()
        by_name = {p.name: p for p in self.profiles}
        failures: list[dict] = []
        for name in self.fallback_order(req):
            profile = by_name[name]
            if profile.kind == "rule-based":
                failures.append({"provider": name, "classification": "unsupported-kind"})
                continue
            try:
                content = chat_completion(
                    profile, messages or [], transport=transport,
                    api_key=(api_keys or {}).get(name, ""),
                    timeout_s=timeout_s, max_retries=max_retries,
                    allow_paid=req.allow_paid, sleep=sleep)
                return name, content, failures
            except ProviderExecutionError as exc:
                failures.append({"provider": name, "classification": exc.classification,
                                 "detail": exc.detail})
        raise ProviderExecutionError(
            "", "all-providers-failed",
            f"no eligible provider completed a chat call: {failures}")


# ---------------------------------------------------------------------------
# Live execution (stdlib HTTP; transport injectable for offline tests)
# ---------------------------------------------------------------------------

class ProviderExecutionError(RuntimeError):
    """Classified provider failure (never a bare socket/JSON exception)."""

    def __init__(self, provider: str, classification: str, detail: str = "") -> None:
        super().__init__(f"{provider or '?'}: {classification}: {detail}")
        self.provider = provider
        self.classification = classification
        self.detail = detail


# transport(method, url, headers, body|None, timeout_s) -> (status, body)
Transport = Callable[[str, str, dict, "bytes | None", float], tuple]
MAX_LOCAL_PROVIDER_RESPONSE_BYTES = 10_000_000


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def _urllib_transport(method: str, url: str, headers: dict,
                      body: "bytes | None", timeout_s: float) -> tuple:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310 - operator-configured endpoint, guarded below
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:  # server answered with an error status
        return exc.code, exc.read() if exc.fp else b""


def _guard_url(provider: str, url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ProviderExecutionError(provider, "invalid-endpoint",
                                     f"base_url must be http(s) with a host: {url[:80]!r}")
    try:
        parsed.port
    except ValueError as exc:
        raise ProviderExecutionError(provider, "invalid-endpoint",
                                     "base_url contains an invalid port") from exc
    if parsed.username or parsed.password:
        raise ProviderExecutionError(provider, "invalid-endpoint",
                                     "credentials in URL are refused; use the api_key argument")
    host = parsed.hostname.lower()
    if provider.lower() == "ollama":
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = False
        if not loopback:
            raise ProviderExecutionError(
                provider,
                "local-endpoint-refused",
                "Ollama endpoints must use a loopback IP literal; use an allowlisted OpenAI-compatible provider for remote servers",
            )
    if host in {"169.254.169.254", "metadata.google.internal", "0.0.0.0"}:
        raise ProviderExecutionError(provider, "ssrf-refused",
                                     "cloud-metadata / unspecified addresses are refused")
    return url


def discover_provider_models(profile: ProviderProfile, *, transport: Callable | None = None,
                            timeout_s: float = 5.0) -> dict:
    """Return a measured model catalog or an honest failure class."""
    if profile.kind == "rule-based":
        return {"provider": profile.name, "status": "measured", "models": ["rule-based"]}
    if not profile.base_url:
        return {"provider": profile.name, "status": "blocked", "models": [], "detail": "no base_url configured"}
    try:
        url = _guard_url(profile.name, _models_url(profile))
        status, body = (transport or _provider_transport(profile))("GET", url, {}, None, timeout_s)
    except ProviderExecutionError as exc:
        return {"provider": profile.name, "status": "blocked", "models": [], "detail": f"{exc.classification}: {exc.detail}"}
    except TimeoutError:
        return {"provider": profile.name, "status": "blocked", "models": [], "detail": "timeout"}
    except OSError as exc:
        return {"provider": profile.name, "status": "blocked", "models": [], "detail": f"unreachable: {type(exc).__name__}"}
    if status != 200:
        return {"provider": profile.name, "status": "blocked", "models": [], "detail": _classify_http(profile, status)}
    try:
        payload = json.loads(body.decode("utf-8", errors="ignore") or "{}")
    except (json.JSONDecodeError, ValueError):
        return {"provider": profile.name, "status": "blocked", "models": [], "detail": "malformed-response"}
    if not isinstance(payload, dict):
        return {"provider": profile.name, "status": "blocked", "models": [], "detail": "malformed-response"}
    return {"provider": profile.name, "status": "measured", "models": parse_models_payload(payload), "detail": "provider models endpoint responded"}


def _models_url(profile: ProviderProfile) -> str:
    base = profile.base_url.rstrip("/")
    if profile.kind == "ollama":
        return f"{base}/api/tags"
    return f"{base}/models" if base.endswith("/v1") else f"{base}/v1/models"


def _direct_transport(method: str, url: str, headers: dict,
                      body: "bytes | None", timeout_s: float) -> tuple:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirectHandler(),
    )
    try:
        with opener.open(request, timeout=timeout_s) as response:
            response_body = response.read(MAX_LOCAL_PROVIDER_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        response_body = exc.read(MAX_LOCAL_PROVIDER_RESPONSE_BYTES + 1) if exc.fp else b""
        if len(response_body) > MAX_LOCAL_PROVIDER_RESPONSE_BYTES:
            raise ProviderExecutionError("ollama", "response-too-large",
                                         f"response exceeded {MAX_LOCAL_PROVIDER_RESPONSE_BYTES} bytes")
        return exc.code, response_body
    if len(response_body) > MAX_LOCAL_PROVIDER_RESPONSE_BYTES:
        raise ProviderExecutionError("ollama", "response-too-large",
                                     f"response exceeded {MAX_LOCAL_PROVIDER_RESPONSE_BYTES} bytes")
    return response.status, response_body


def _provider_transport(profile: ProviderProfile) -> Callable:
    return _direct_transport if profile.kind == "ollama" else _urllib_transport


def _chat_url(profile: ProviderProfile) -> str:
    base = profile.base_url.rstrip("/")
    if profile.kind == "ollama":
        return f"{base}/api/chat"
    return f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions"


def _classify_http(profile: ProviderProfile, status: int) -> str:
    if status in {401, 403}:
        return "auth-refused"
    if status == 404:
        return "endpoint-not-found (check base_url/model)"
    if status == 429:
        return "rate-limited"
    if status >= 500:
        return "provider-5xx"
    return f"http-{status}"


def probe_provider(profile: ProviderProfile, *, transport: Callable | None = None,
                   timeout_s: float = 5.0) -> HealthRecord:
    """Real GET health probe. Network absence/config errors -> unhealthy
    with a classified detail, never an exception to the caller."""
    if profile.kind == "rule-based":
        return HealthRecord(profile.name, "healthy", 0.0, detail="local rule-based; no network")
    if not profile.base_url:
        return HealthRecord(profile.name, "unhealthy", None, detail="no base_url configured")
    started = time.time()
    try:
        url = _guard_url(profile.name, _models_url(profile))
        status, body = (transport or _provider_transport(profile))("GET", url, {}, None, timeout_s)
    except ProviderExecutionError as exc:
        return HealthRecord(profile.name, "unhealthy", None, detail=f"{exc.classification}: {exc.detail}")
    except TimeoutError:
        return HealthRecord(profile.name, "unhealthy", None, detail="timeout")
    except OSError as exc:
        return HealthRecord(profile.name, "unhealthy", None,
                            detail=f"unreachable: {type(exc).__name__}: {exc}")
    latency = round((time.time() - started) * 1000, 1)
    if status != 200:
        return HealthRecord(profile.name, "unhealthy", latency,
                            detail=_classify_http(profile, status))
    try:
        payload = json.loads(body.decode("utf-8", errors="ignore") or "{}")
    except (json.JSONDecodeError, ValueError):
        return HealthRecord(profile.name, "unhealthy", latency, detail="malformed-response")
    models = parse_models_payload(payload) if isinstance(payload, dict) else []
    return HealthRecord(profile.name, "healthy", latency,
                        detail=f"models={len(models)}" + (f" first={models[0]}" if models else ""))


@dataclass
class ToolChatResult:
    content: str
    tool_calls: list[dict] = field(default_factory=list)  # {id, name, arguments}


def _send_chat(profile: ProviderProfile, messages: list[dict], *,
               transport: Callable | None, api_key: str, timeout_s: float,
               max_retries: int, backoff_s: float, allow_paid: bool,
               sleep: Callable | None, tools: list[dict] | None = None) -> dict:
    """Shared send path for chat_completion/chat_completion_tools: guards,
    retry classification, and payload parsing live here exactly once."""
    if profile.paid and not allow_paid:
        raise ProviderExecutionError(profile.name, "paid-not-allowed",
                                     "paid provider execution requires allow_paid=True")
    if profile.kind == "rule-based":
        raise ProviderExecutionError(profile.name, "unsupported-kind",
                                     "rule-based profile has no chat transport in this layer")
    if not profile.base_url or not profile.model:
        raise ProviderExecutionError(profile.name, "not-configured",
                                     "base_url and model are both required")
    url = _guard_url(profile.name, _chat_url(profile))
    payload: dict = {"model": profile.model, "messages": messages, "stream": False}
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", **profile.custom_headers}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"  # sent, never logged/returned
    send = transport or _provider_transport(profile)
    sleep_fn = sleep or time.sleep
    last: ProviderExecutionError | None = None
    for attempt in range(max_retries + 1):
        try:
            status, raw = send("POST", url, headers, body, timeout_s)
        except ProviderExecutionError:
            raise
        except TimeoutError:
            last = ProviderExecutionError(profile.name, "timeout", f"no answer in {timeout_s}s")
        except OSError as exc:
            last = ProviderExecutionError(profile.name, "unreachable", f"{type(exc).__name__}: {exc}")
        else:
            if status == 200:
                return _parse_payload(profile, raw)
            classification = _classify_http(profile, status)
            if status != 429 and status < 500:
                raise ProviderExecutionError(profile.name, classification,
                                             f"HTTP {status} (not retried)")
            last = ProviderExecutionError(profile.name, classification, f"HTTP {status}")
        if attempt < max_retries:
            sleep_fn(min(backoff_s * (2 ** attempt), 4.0))
    assert last is not None
    raise last


def chat_completion(profile: ProviderProfile, messages: list[dict], *,
                    transport: Callable | None = None, api_key: str = "",
                    timeout_s: float = 30.0, max_retries: int = 2,
                    backoff_s: float = 0.25, allow_paid: bool = False,
                    sleep: Callable | None = None) -> str:
    """One real chat completion. Retries only transient classes
    (timeout/connection/429/5xx) with bounded backoff; 4xx and malformed
    payloads fail immediately. Paid profiles need explicit allow_paid."""
    payload = _send_chat(profile, messages, transport=transport, api_key=api_key,
                         timeout_s=timeout_s, max_retries=max_retries,
                         backoff_s=backoff_s, allow_paid=allow_paid, sleep=sleep)
    return _extract_content(profile, payload)


def chat_completion_tools(profile: ProviderProfile, messages: list[dict],
                          tools: list[dict], *,
                          transport: Callable | None = None, api_key: str = "",
                          timeout_s: float = 30.0, max_retries: int = 2,
                          backoff_s: float = 0.25, allow_paid: bool = False,
                          sleep: Callable | None = None) -> ToolChatResult:
    """Chat with function tools. Returns normalized tool calls
    ({id, name, arguments}) alongside any text content. A response with
    neither content nor tool calls is classified malformed."""
    payload = _send_chat(profile, messages, transport=transport, api_key=api_key,
                         timeout_s=timeout_s, max_retries=max_retries,
                         backoff_s=backoff_s, allow_paid=allow_paid, sleep=sleep,
                         tools=tools)
    tool_calls = _extract_tool_calls(profile, payload)
    message = _payload_message(profile, payload)
    content = message.get("content")
    if not tool_calls and (not isinstance(content, str) or not content):
        raise ProviderExecutionError(profile.name, "malformed-response",
                                     "response contained no content and no tool calls")
    return ToolChatResult(content=content if isinstance(content, str) else "",
                          tool_calls=tool_calls)


def _parse_payload(profile: ProviderProfile, raw: bytes) -> dict:
    try:
        payload = json.loads(raw.decode("utf-8", errors="ignore"))
    except (json.JSONDecodeError, ValueError) as exc:
        raise ProviderExecutionError(profile.name, "malformed-response", str(exc)) from exc
    if not isinstance(payload, dict):
        raise ProviderExecutionError(profile.name, "malformed-response", "payload is not an object")
    return payload


def _payload_message(profile: ProviderProfile, payload: dict) -> dict:
    if profile.kind == "ollama":
        return payload.get("message") or {}
    choices = payload.get("choices") or []
    return (choices[0].get("message") or {}) if choices else {}


def _extract_content(profile: ProviderProfile, payload: dict) -> str:
    content = _payload_message(profile, payload).get("content") or ""
    if not isinstance(content, str) or not content:
        raise ProviderExecutionError(profile.name, "malformed-response",
                                     "response contained no message content")
    return content


def _extract_tool_calls(profile: ProviderProfile, payload: dict) -> list[dict]:
    raw_calls = _payload_message(profile, payload).get("tool_calls") or []
    normalized: list[dict] = []
    for i, call in enumerate(raw_calls):
        if not isinstance(call, dict):
            continue
        fn = call.get("function") or {}
        name = fn.get("name") or call.get("name")
        if not name:
            continue
        args = fn.get("arguments", call.get("arguments", {}))
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except json.JSONDecodeError:
                args = {"_raw": args}
        if not isinstance(args, dict):
            args = {"_raw": args}
        normalized.append({"id": str(call.get("id") or f"call_{i}"),
                           "name": str(name), "arguments": args})
    return normalized
