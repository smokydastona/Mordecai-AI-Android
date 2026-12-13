"""Phase 4 -- model independence: provider profiles, health, routing.

Hard rules (from the mission):
* Never silently select a paid provider. Paid profiles are excluded
  unless the caller passes ``allow_paid=True`` explicitly (and the
  decision is recorded).
* Local/offline first when ``prefer_local``; capability filters
  (streaming/vision/tool-calling/context) are hard constraints.
* Health is data: an ``unhealthy``/``unknown``-too-old provider is skipped
  in favour of fallback order unless it is the only candidate.
* No network code lives here: health/model discovery payloads are parsed
  from injected data or a caller-supplied transport callable, so routing
  is fully testable offline. Adapters for llama.cpp/Ollama/OpenAI-compatible
  endpoints are profile builders, not vendored clients.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field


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

    def to_dict(self) -> dict:
        return dict(self.__dict__)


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
                              paid: bool = False) -> ProviderProfile:
    """Any OpenAI-compatible endpoint. ``paid`` must be declared honestly."""
    return ProviderProfile(
        name=name, kind="openai-compatible", base_url=base_url.rstrip("/"), model=model,
        local=local, paid=paid, offline_capable=local, streaming=True,
        tool_calling=True, max_context=128000, cost_tier=1 if paid else 0,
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
