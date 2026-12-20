"""Persistent, versioned provider registry for Mordecai Provider Intelligence.

The registry is the single source of truth for provider and model metadata. It is
intentionally dependency-free (Python standard library only) so it can be reused
by Mordecai Android, mordecai-plugin, Mordecai Cloud, Hive nodes, and other hosts
without pulling in the Android UI or the full Python runtime.

All provider and model identifiers are stable strings. Every persisted fact carries
provenance (source URLs and retrieval timestamps) so community-discovered metadata
is never mistaken for verified ground truth.

A provider is eligible for automatic routing only when all of the following hold:
* it is enabled,
* its category is a free-eligible category (never card-required, trial/promotional,
  or paid),
* it has passed verification (``verification_status == "verified"``), and
* ``auto_routable`` is explicitly true.

Being listed in the registry does NOT make a provider routable.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Any


REGISTRY_SCHEMA_VERSION = 2
REGISTRY_FILENAME = "provider_registry.json"
MIGRATIONS_FILENAME = "registry_migrations.json"

# A free trial is not a permanent free tier, so trial/promotional providers are
# never eligible for automatic routing regardless of current behavior.
_NON_ROUTABLE_CATEGORIES = frozenset({
    "card-required",
    "trial-promotional",
    "paid",
})

_FREE_ELIGIBLE_CATEGORIES = frozenset({
    "permanent-free",
    "free-renewable-quota",
    "anonymous-free",
    "free-with-account",
    "local-inference",
    "self-hosted",
})


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _enum_value(value: Any) -> Any:
    """Return the underlying value of an enum, or the value unchanged.

    On this interpreter ``str(some_str_enum_member)`` yields the member name
    rather than its value, so callers must read ``.value`` explicitly to get
    the stable string used in serialized metadata.
    """
    return getattr(value, "value", value)


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class ProviderCategory(str, Enum):
    PERMANENT_FREE = "permanent-free"
    FREE_RENEWABLE_QUOTA = "free-renewable-quota"
    ANONYMOUS_FREE = "anonymous-free"
    FREE_WITH_ACCOUNT = "free-with-account"
    CARD_REQUIRED = "card-required"
    TRIAL_PROMOTIONAL = "trial-promotional"
    LOCAL_INFERENCE = "local-inference"
    SELF_HOSTED = "self-hosted"
    PAID = "paid"


class VerificationStatus(str, Enum):
    UNVERIFIED = "unverified"
    PENDING = "pending"
    VERIFIED = "verified"
    FAILED = "failed"
    RETIRED = "retired"


class HealthStatus(str, Enum):
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNAVAILABLE = "unavailable"


class ApiProtocol(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    CUSTOM = "custom"
    OLLAMA = "ollama"
    LLAMA_CPP = "llama-cpp"
    NATIVE = "native"


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ModelRateLimit:
    """Documented rate limits for a model or provider.

    Fields are intentionally optional: a provider that does not expose a limit
    leaves it ``None`` rather than inventing a value.
    """

    requests_per_minute: int | None = None
    tokens_per_minute: int | None = None
    requests_per_day: int | None = None
    tokens_per_day: int | None = None
    notes: str = ""


@dataclass(frozen=True)
class ModelRecord:
    model_id: str
    name: str
    context_window: int | None = None
    capabilities: list[str] = field(default_factory=list)
    free_tier_eligible: bool = False
    rate_limits: ModelRateLimit = field(default_factory=ModelRateLimit)
    known_limitations: list[str] = field(default_factory=list)
    verified: bool = False
    provenance: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["rate_limits"] = asdict(self.rate_limits)
        return data

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "ModelRecord":
        rate = data.get("rate_limits") or {}
        if not isinstance(rate, dict):
            rate = {}
        return ModelRecord(
            model_id=str(data["model_id"]),
            name=str(data.get("name", data["model_id"])),
            context_window=data.get("context_window"),
            capabilities=list(data.get("capabilities") or []),
            free_tier_eligible=bool(data.get("free_tier_eligible", False)),
            rate_limits=ModelRateLimit(
                requests_per_minute=rate.get("requests_per_minute"),
                tokens_per_minute=rate.get("tokens_per_minute"),
                requests_per_day=rate.get("requests_per_day"),
                tokens_per_day=rate.get("tokens_per_day"),
                notes=str(rate.get("notes", "")),
            ),
            known_limitations=list(data.get("known_limitations") or []),
            verified=bool(data.get("verified", False)),
            provenance=list(data.get("provenance") or []),
        )


@dataclass(frozen=True)
class ProviderQuota:
    """Quota information exactly as exposed by a provider.

    ``remaining`` is ``None`` when the provider does not expose it. Consumers must
    label such cases as estimates rather than inventing a number.
    """

    daily_limit: int | None = None
    monthly_limit: int | None = None
    reset_time: str | None = None  # ISO-8601
    remaining: int | None = None
    remaining_is_estimate: bool = False
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(data: dict[str, Any] | None) -> "ProviderQuota | None":
        if data is None:
            return None
        return ProviderQuota(
            daily_limit=data.get("daily_limit"),
            monthly_limit=data.get("monthly_limit"),
            reset_time=data.get("reset_time"),
            remaining=data.get("remaining"),
            remaining_is_estimate=bool(data.get("remaining_is_estimate", False)),
            notes=str(data.get("notes", "")),
        )


@dataclass(frozen=True)
class ProviderRecord:
    provider_id: str
    name: str
    category: str  # ProviderCategory value
    api_base_url: str | None = None
    api_protocol: str = ApiProtocol.CUSTOM
    auth_requirements: list[str] = field(default_factory=list)
    models: dict[str, ModelRecord] = field(default_factory=dict)
    streaming_support: bool = False
    tool_calling_support: bool = False
    vision_support: bool = False
    embedding_support: bool = False
    structured_output_support: bool = False
    free_tier_classification: str = ProviderCategory.PAID
    rate_limits: ModelRateLimit = field(default_factory=ModelRateLimit)
    quota: ProviderQuota | None = None
    geographic_restrictions: list[str] = field(default_factory=list)
    account_required: bool = False
    card_required: bool = False
    terms_of_service_url: str | None = None
    privacy_policy_url: str | None = None
    last_verification_timestamp: str | None = None
    verification_status: str = VerificationStatus.UNVERIFIED
    health_status: str = HealthStatus.UNKNOWN
    known_limitations: list[str] = field(default_factory=list)
    enabled: bool = True
    auto_routable: bool = False
    provenance: list[str] = field(default_factory=list)
    discovered_at: str | None = None
    updated_at: str = field(default_factory=_now)

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "name": self.name,
            "category": _enum_value(self.category),
            "api_base_url": self.api_base_url,
            "api_protocol": _enum_value(self.api_protocol),
            "auth_requirements": list(self.auth_requirements),
            "models": {mid: m.to_dict() for mid, m in self.models.items()},
            "streaming_support": self.streaming_support,
            "tool_calling_support": self.tool_calling_support,
            "vision_support": self.vision_support,
            "embedding_support": self.embedding_support,
            "structured_output_support": self.structured_output_support,
            "free_tier_classification": _enum_value(self.free_tier_classification),
            "rate_limits": asdict(self.rate_limits),
            "quota": self.quota.to_dict() if self.quota else None,
            "geographic_restrictions": list(self.geographic_restrictions),
            "account_required": self.account_required,
            "card_required": self.card_required,
            "terms_of_service_url": self.terms_of_service_url,
            "privacy_policy_url": self.privacy_policy_url,
            "last_verification_timestamp": self.last_verification_timestamp,
            "verification_status": _enum_value(self.verification_status),
            "health_status": _enum_value(self.health_status),
            "known_limitations": list(self.known_limitations),
            "enabled": self.enabled,
            "auto_routable": self.auto_routable,
            "provenance": list(self.provenance),
            "discovered_at": self.discovered_at,
            "updated_at": self.updated_at,
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "ProviderRecord":
        models: dict[str, ModelRecord] = {}
        for mid, mraw in (data.get("models") or {}).items():
            if isinstance(mraw, dict):
                models[str(mid)] = ModelRecord.from_dict(mraw)
        return ProviderRecord(
            provider_id=str(data["provider_id"]),
            name=str(data.get("name", data["provider_id"])),
            category=str(data.get("category", ProviderCategory.PAID)),
            api_base_url=data.get("api_base_url"),
            api_protocol=str(data.get("api_protocol", ApiProtocol.CUSTOM)),
            auth_requirements=list(data.get("auth_requirements") or []),
            models=models,
            streaming_support=bool(data.get("streaming_support", False)),
            tool_calling_support=bool(data.get("tool_calling_support", False)),
            vision_support=bool(data.get("vision_support", False)),
            embedding_support=bool(data.get("embedding_support", False)),
            structured_output_support=bool(data.get("structured_output_support", False)),
            free_tier_classification=str(
                data.get("free_tier_classification", ProviderCategory.PAID)
            ),
            rate_limits=ModelRateLimit(**{
                k: v for k, v in (data.get("rate_limits") or {}).items()
                if k in ("requests_per_minute", "tokens_per_minute",
                         "requests_per_day", "tokens_per_day", "notes")
            }),
            quota=ProviderQuota.from_dict(data.get("quota")),
            geographic_restrictions=list(data.get("geographic_restrictions") or []),
            account_required=bool(data.get("account_required", False)),
            card_required=bool(data.get("card_required", False)),
            terms_of_service_url=data.get("terms_of_service_url"),
            privacy_policy_url=data.get("privacy_policy_url"),
            last_verification_timestamp=data.get("last_verification_timestamp"),
            verification_status=str(
                data.get("verification_status", VerificationStatus.UNVERIFIED)
            ),
            health_status=str(data.get("health_status", HealthStatus.UNKNOWN)),
            known_limitations=list(data.get("known_limitations") or []),
            enabled=bool(data.get("enabled", True)),
            auto_routable=bool(data.get("auto_routable", False)),
            provenance=list(data.get("provenance") or []),
            discovered_at=data.get("discovered_at"),
            updated_at=str(data.get("updated_at") or _now()),
        )

    # ------------------------------------------------------------------
    # Derived eligibility
    # ------------------------------------------------------------------

    def is_free_eligible(self) -> bool:
        """True when the provider's category is a free-eligible category.

        This is a classification statement, not a guarantee the provider works.
        """
        return self.category in _FREE_ELIGIBLE_CATEGORIES

    def can_auto_route(self) -> bool:
        """True only when the provider may be selected by automatic routing.

        Requires enablement, an explicit auto-routable flag, a free-eligible
        category, and verified status. Paid, card-required, and trial/promotional
        providers are never auto-routable.
        """
        if not self.enabled:
            return False
        if not self.auto_routable:
            return False
        if not self.is_free_eligible():
            return False
        if self.category in _NON_ROUTABLE_CATEGORIES:
            return False
        if self.verification_status != VerificationStatus.VERIFIED:
            return False
        return True

    def supports(self, capability: str) -> bool:
        return {
            "streaming": self.streaming_support,
            "tool_calling": self.tool_calling_support,
            "vision": self.vision_support,
            "embedding": self.embedding_support,
            "structured_output": self.structured_output_support,
        }.get(capability, False)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


class ProviderRegistry:
    """Thread-safe, schema-versioned, persisted provider registry.

    Providers are keyed by stable ``provider_id``; models within a provider are
    keyed by stable ``model_id``. Writes are atomic (temp file + os.replace).
    """

    def __init__(self, store_dir: str | Path) -> None:
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.store_dir / REGISTRY_FILENAME
        self._lock = threading.RLock()
        self._providers: dict[str, ProviderRecord] = {}
        self._schema_version = REGISTRY_SCHEMA_VERSION
        self._migrations: list[dict[str, Any]] = []
        self._load()

    # ------------------------------------------------------------------
    # Loading / saving
    # ------------------------------------------------------------------

    def _load(self) -> None:
        with self._lock:
            if not self.path.exists():
                self._providers = {}
                self._schema_version = REGISTRY_SCHEMA_VERSION
                self._migrations = []
                return
            try:
                with self.path.open("r", encoding="utf-8") as handle:
                    data = json.load(handle)
            except (OSError, ValueError):
                # A corrupted registry must not take down the host. Start fresh
                # rather than silently fabricating provider metadata.
                self._providers = {}
                self._schema_version = REGISTRY_SCHEMA_VERSION
                self._migrations = []
                return
            self._schema_version = int(data.get("schema_version", 1))
            self._migrations = list(data.get("migrations") or [])
            self._providers = {}
            for provider_id, raw in (data.get("providers") or {}).items():
                if not isinstance(raw, dict):
                    continue
                try:
                    self._providers[str(provider_id)] = ProviderRecord.from_dict(raw)
                except (KeyError, TypeError, ValueError):
                    # Skip individual malformed provider entries; keep the rest.
                    continue

    def save(self) -> None:
        with self._lock:
            payload: dict[str, Any] = {
                "schema_version": self._schema_version,
                "updated_at": _now(),
                "migrations": self._migrations,
                "providers": {
                    pid: record.to_dict() for pid, record in self._providers.items()
                },
            }
            tmp_path = self.path.with_name(self.path.name + ".tmp")
            with tmp_path.open("w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, sort_keys=True)
            os.replace(tmp_path, self.path)

    # ------------------------------------------------------------------
    # Schema versioning and safe migrations
    # ------------------------------------------------------------------

    @property
    def schema_version(self) -> int:
        return self._schema_version

    def migrations(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(m) for m in self._migrations]

    def migrate_to(self, target_version: int) -> list[str]:
        """Apply safe, additive migrations up to ``target_version``.

        Returns the list of migration steps applied. Migrations never delete or
        rewrite provider metadata; they only add fields and backfill defaults.
        """
        applied: list[str] = []
        with self._lock:
            while self._schema_version < target_version:
                next_version = self._schema_version + 1
                step = getattr(
                    self, f"_migrate_{self._schema_version}_to_{next_version}", None
                )
                if step is None:
                    break
                before = len(self._providers)
                step()
                after = len(self._providers)
                self._migrations.append({
                    "from": self._schema_version,
                    "to": next_version,
                    "applied_at": _now(),
                    "provider_count_before": before,
                    "provider_count_after": after,
                })
                self._schema_version = next_version
                applied.append(f"{next_version - 1} -> {next_version}")
            return applied

    def _migrate_1_to_2(self) -> None:
        """Backfill auto_routable=false and verification_status=unverified for
        providers imported before verification existed."""
        for record in self._providers.values():
            if record.auto_routable and record.verification_status != VerificationStatus.VERIFIED:
                object.__setattr__(
                    record, "auto_routable", False
                )
            if not record.verification_status:
                object.__setattr__(record, "verification_status", VerificationStatus.UNVERIFIED)
            if not record.health_status:
                object.__setattr__(record, "health_status", HealthStatus.UNKNOWN)

    # ------------------------------------------------------------------
    # Provider CRUD
    # ------------------------------------------------------------------

    def register_provider(self, provider: ProviderRecord) -> None:
        """Upsert a provider record and persist."""
        if not provider.provider_id:
            raise ValueError("provider_id is required")
        with self._lock:
            now = _now()
            existing = self._providers.get(provider.provider_id)
            updated = ProviderRecord(
                provider_id=provider.provider_id,
                name=provider.name,
                category=provider.category,
                api_base_url=provider.api_base_url,
                api_protocol=provider.api_protocol,
                auth_requirements=list(provider.auth_requirements),
                models={mid: m for mid, m in provider.models.items()},
                streaming_support=provider.streaming_support,
                tool_calling_support=provider.tool_calling_support,
                vision_support=provider.vision_support,
                embedding_support=provider.embedding_support,
                structured_output_support=provider.structured_output_support,
                free_tier_classification=provider.free_tier_classification,
                rate_limits=provider.rate_limits,
                quota=provider.quota,
                geographic_restrictions=list(provider.geographic_restrictions),
                account_required=provider.account_required,
                card_required=provider.card_required,
                terms_of_service_url=provider.terms_of_service_url,
                privacy_policy_url=provider.privacy_policy_url,
                last_verification_timestamp=provider.last_verification_timestamp,
                verification_status=provider.verification_status,
                health_status=provider.health_status,
                known_limitations=list(provider.known_limitations),
                enabled=provider.enabled,
                auto_routable=provider.auto_routable,
                provenance=list(provider.provenance),
                discovered_at=existing.discovered_at if existing else now,
                updated_at=now,
            )
            self._providers[provider.provider_id] = updated
            self.save()

    def get_provider(self, provider_id: str) -> ProviderRecord | None:
        with self._lock:
            return self._providers.get(provider_id)

    def list_providers(self, enabled_only: bool = False) -> list[ProviderRecord]:
        with self._lock:
            providers = list(self._providers.values())
        if enabled_only:
            providers = [p for p in providers if p.enabled]
        return sorted(providers, key=lambda p: p.name)

    def provider_ids(self) -> list[str]:
        with self._lock:
            return sorted(self._providers)

    def enable_provider(self, provider_id: str) -> bool:
        return self._set_enabled(provider_id, True)

    def disable_provider(self, provider_id: str) -> bool:
        return self._set_enabled(provider_id, False)

    def _set_enabled(self, provider_id: str, enabled: bool) -> bool:
        with self._lock:
            record = self._providers.get(provider_id)
            if record is None:
                return False
            if record.enabled == enabled:
                return True
            object.__setattr__(record, "enabled", enabled)
            object.__setattr__(record, "updated_at", _now())
            # Disabling a provider revokes its auto-routing privilege until it is
            # explicitly re-enabled and re-verified.
            if not enabled:
                object.__setattr__(record, "auto_routable", False)
            self.save()
            return True

    def set_auto_routable(self, provider_id: str, auto_routable: bool) -> bool:
        """Explicitly grant or revoke automatic-routing eligibility.

        Callers (verification, admin) must still respect ``can_auto_route()``,
        which re-checks category and verification status.
        """
        with self._lock:
            record = self._providers.get(provider_id)
            if record is None:
                return False
            if record.auto_routable == auto_routable:
                return True
            object.__setattr__(record, "auto_routable", auto_routable)
            object.__setattr__(record, "updated_at", _now())
            self.save()
            return True

    def set_verification_status(
        self,
        provider_id: str,
        status: str,
        *,
        timestamp: str | None = None,
        health: str | None = None,
    ) -> bool:
        with self._lock:
            record = self._providers.get(provider_id)
            if record is None:
                return False
            object.__setattr__(
                record, "verification_status", _enum_value(status)
            )
            object.__setattr__(
                record, "last_verification_timestamp", timestamp or _now()
            )
            if health is not None:
                object.__setattr__(record, "health_status", _enum_value(health))
            object.__setattr__(record, "updated_at", _now())
            # Verification failure revokes auto-routing; success does not grant it
            # automatically — the caller must also call set_auto_routable.
            if str(status) != VerificationStatus.VERIFIED:
                object.__setattr__(record, "auto_routable", False)
            self.save()
            return True

    def set_health(self, provider_id: str, health_status: str) -> bool:
        with self._lock:
            record = self._providers.get(provider_id)
            if record is None:
                return False
            object.__setattr__(record, "health_status", _enum_value(health_status))
            object.__setattr__(record, "updated_at", _now())
            self.save()
            return True

    def disable_category(self, category: str) -> int:
        """Disable every provider in the given category. Returns count changed."""
        changed = 0
        with self._lock:
            for record in self._providers.values():
                if record.category == category and record.enabled:
                    object.__setattr__(record, "enabled", False)
                    object.__setattr__(record, "auto_routable", False)
                    object.__setattr__(record, "updated_at", _now())
                    changed += 1
            if changed:
                self.save()
        return changed

    # ------------------------------------------------------------------
    # Model lookup
    # ------------------------------------------------------------------

    def get_model(self, provider_id: str, model_id: str) -> ModelRecord | None:
        provider = self.get_provider(provider_id)
        if provider is None:
            return None
        return provider.models.get(model_id)

    def list_models(self, provider_id: str) -> list[ModelRecord]:
        provider = self.get_provider(provider_id)
        if provider is None:
            return []
        return sorted(provider.models.values(), key=lambda m: m.name)

    # ------------------------------------------------------------------
    # Routing eligibility views
    # ------------------------------------------------------------------

    def auto_routable_providers(self) -> list[ProviderRecord]:
        """Providers eligible for automatic routing (verified free providers)."""
        with self._lock:
            return sorted(
                (p for p in self._providers.values() if p.can_auto_route()),
                key=lambda p: p.name,
            )

    def free_eligible_providers(self) -> list[ProviderRecord]:
        """All providers in a free-eligible category (not necessarily verified)."""
        with self._lock:
            return sorted(
                (p for p in self._providers.values() if p.is_free_eligible()),
                key=lambda p: p.name,
            )

    def non_free_providers(self) -> list[ProviderRecord]:
        """Providers that must never enter automatic routing (paid/card/trial)."""
        with self._lock:
            return sorted(
                (p for p in self._providers.values()
                 if p.category in _NON_ROUTABLE_CATEGORIES),
                key=lambda p: p.name,
            )

    def summary(self) -> dict[str, Any]:
        with self._lock:
            total = len(self._providers)
            by_category: dict[str, int] = {}
            by_status: dict[str, int] = {}
            routable = 0
            for record in self._providers.values():
                by_category[record.category] = by_category.get(record.category, 0) + 1
                by_status[record.verification_status] = by_status.get(
                    record.verification_status, 0
                ) + 1
                if record.can_auto_route():
                    routable += 1
            return {
                "schema_version": self._schema_version,
                "provider_count": total,
                "auto_routable_count": routable,
                "by_category": by_category,
                "by_verification_status": by_status,
                "migrations": len(self._migrations),
            }
