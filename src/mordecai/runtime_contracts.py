from __future__ import annotations

import argparse
import json
from pathlib import Path

from mordecai_core.runtime import RuntimeComponents, get_runtime_components


CONTRACT_VERSION = 1


def provider_registry_snapshot(components: RuntimeComponents) -> dict[str, object]:
    """Snapshot of the provider registry, combining the legacy catalog with the
    new Provider Intelligence registry (verification, free-tier, quota, health)."""
    settings = components.runtime.settings
    preferred_provider = components.runtime.provider_router.preferred_provider_name()
    registry = components.provider_registry

    providers: list[dict[str, object]] = []
    capabilities_matrix = components.provider_catalog.capabilities_matrix()

    for provider_name in components.provider_catalog.names():
        capabilities = capabilities_matrix[provider_name]
        entry: dict[str, object] = {
            "name": provider_name,
            "integration_type": "local" if capabilities["local"] else "remote",
            "local": capabilities["local"],
            "streaming": capabilities["streaming"],
            "vision": capabilities["vision"],
            "tool_calling": capabilities["tool_calling"],
            "max_context": capabilities["max_context"],
            "preferred": provider_name == preferred_provider,
            "configured_default": provider_name == settings.default_provider,
        }

        # Merge new registry data if the provider exists there.
        record = registry.get_provider(provider_name)
        if record is not None:
            entry.update(
                {
                    "category": record.category,
                    "free_tier_classification": record.free_tier_classification,
                    "verification_status": record.verification_status,
                    "health_status": record.health_status,
                    "auto_routable": record.auto_routable,
                    "enabled": record.enabled,
                    "api_base_url": record.api_base_url,
                    "api_protocol": record.api_protocol,
                    "auth_requirements": record.auth_requirements,
                    "card_required": record.card_required,
                    "account_required": record.account_required,
                    "geographic_restrictions": record.geographic_restrictions,
                    "known_limitations": record.known_limitations,
                    "last_verification_timestamp": record.last_verification_timestamp,
                    "provenance": record.provenance,
                }
            )
            # Quota snapshot.
            if record.quota is not None:
                entry["quota"] = {
                    "daily_limit": record.quota.daily_limit,
                    "monthly_limit": record.quota.monthly_limit,
                    "remaining": record.quota.remaining,
                    "remaining_is_estimate": record.quota.remaining_is_estimate,
                    "reset_time": record.quota.reset_time,
                }
            # Rate limits.
            entry["rate_limits"] = {
                "requests_per_minute": record.rate_limits.requests_per_minute,
                "tokens_per_minute": record.rate_limits.tokens_per_minute,
                "requests_per_day": record.rate_limits.requests_per_day,
                "tokens_per_day": record.rate_limits.tokens_per_day,
                "notes": record.rate_limits.notes,
            }
            # Models.
            models_list = []
            for model_id, model in record.models.items():
                models_list.append(
                    {
                        "model_id": model.model_id,
                        "name": model.name,
                        "context_window": model.context_window,
                        "capabilities": model.capabilities,
                        "free_tier_eligible": model.free_tier_eligible,
                        "verified": model.verified,
                        "known_limitations": model.known_limitations,
                        "provenance": model.provenance,
                    }
                )
            entry["models"] = models_list

        providers.append(entry)

    return {
        "contract": "provider-registry",
        "version": CONTRACT_VERSION,
        "mode": settings.mode,
        "configured_default_provider": settings.default_provider,
        "preferred_provider": preferred_provider,
        "providers": providers,
        "summary": registry.summary(),
    }


def tool_manifest_snapshot(components: RuntimeComponents) -> dict[str, object]:
    settings = components.runtime.settings
    tools = components.tool_registry.capability_manifest()
    return {
        "contract": "tool-manifest",
        "version": CONTRACT_VERSION,
        "mode": settings.mode,
        "tool_count": len(tools),
        "tools": tools,
    }


def export_runtime_contracts(output_dir: Path, components: RuntimeComponents | None = None) -> dict[str, str]:
    components = components or get_runtime_components()
    output_dir.mkdir(parents=True, exist_ok=True)

    provider_registry_path = output_dir / "provider-registry.json"
    tool_manifest_path = output_dir / "tool-manifest.json"

    provider_registry_path.write_text(
        json.dumps(provider_registry_snapshot(components), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tool_manifest_path.write_text(
        json.dumps(tool_manifest_snapshot(components), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    return {
        "provider_registry": provider_registry_path.as_posix(),
        "tool_manifest": tool_manifest_path.as_posix(),
    }


def main(argv: list[str] | None = None) -> int:
    components = get_runtime_components()
    parser = argparse.ArgumentParser(description="Export Mordecai runtime provider and tool contracts.")
    parser.add_argument(
        "--export-dir",
        default=str(components.runtime.settings.state_dir / "contracts"),
        help="Directory where provider-registry.json and tool-manifest.json will be written.",
    )
    args = parser.parse_args(argv)

    exported = export_runtime_contracts(Path(args.export_dir), components)
    print(json.dumps(exported, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
