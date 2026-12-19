"""Phase 1 -- machine-readable resource catalogue with vetting rules.

Reads ``resources.json`` (207 resources distilled from the engineering
resource library). Enforces the programme's core safety rule: an entry
whose licence has not been verified upstream may not be marked
``direct_integration`` (code/tool adoption), with two documented
exceptions for non-code guidance/service adoptions Mordecai already uses
(OWASP public guidance documents, GitHub Actions CI service).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DISPOSITIONS = {"direct_integration", "selective_adaptation", "research_only", "rejected"}
PRIORITIES = {"essential", "high", "medium", "later"}
FOOTPRINTS = {"minimal", "moderate", "heavy"}
ANDROID_COMPAT = {"native", "linux_host_only", "none", "unknown"}
REQUIRED_FIELDS = (
    "name", "url", "category", "license", "license_status", "disposition",
    "priority", "android_compatibility", "linux_compatible", "offline_capable",
    "footprint", "supported_os", "supported_languages", "hardware_requirements",
    "maintenance", "last_checked", "security_considerations", "techniques",
    "mordecai_integration",
)
# Guidance documents / services already in use -- adoption is not code reuse.
_UNVERIFIED_DIRECT_EXCEPTIONS = {
    "OWASP LLM Top 10", "OWASP Agentic AI Threats", "OWASP Cheat Sheet Series",
    "GitHub Actions",
}
# Licences that bar copying code into Mordecai (study ideas / external-tool use only).
# Note: LGPL entries must not match -- hence versioned GPL tokens, not bare "GPL".
_COPY_BARRED = ("AGPL", "GPL-2.0", "GPL-3.0")


@dataclass(frozen=True)
class Resource:
    name: str
    url: str
    category: str
    license: str
    license_status: str
    disposition: str
    priority: str
    android_compatibility: str
    linux_compatible: bool
    offline_capable: bool
    footprint: str
    supported_os: tuple[str, ...] = ()
    supported_languages: tuple[str, ...] = ()
    hardware_requirements: str = ""
    maintenance: str = ""
    last_checked: str = ""
    security_considerations: str = ""
    techniques: str = ""
    mordecai_integration: str = ""

    @property
    def copy_barred(self) -> bool:
        return any(tok in self.license for tok in _COPY_BARRED)

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        d["supported_os"] = list(self.supported_os)
        d["supported_languages"] = list(self.supported_languages)
        d["copy_barred"] = self.copy_barred
        return d


@dataclass
class Catalogue:
    resources: list[Resource] = field(default_factory=list)
    schema_version: int = 1

    def __len__(self) -> int:
        return len(self.resources)

    def by_name(self, name: str) -> Resource | None:
        for r in self.resources:
            if r.name.lower() == name.lower():
                return r
        return None

    def by_disposition(self, disposition: str) -> list[Resource]:
        return [r for r in self.resources if r.disposition == disposition]

    def by_category(self, category: str) -> list[Resource]:
        return [r for r in self.resources if r.category == category]

    def essentials(self) -> list[Resource]:
        return [r for r in self.resources if r.priority == "essential"]

    def direct_integration_candidates(self) -> list[Resource]:
        return [r for r in self.resources if r.disposition == "direct_integration"]

    def search(
        self,
        query: str = "",
        *,
        category: str | None = None,
        disposition: str | None = None,
        license_status: str | None = None,
        android_compatibility: str | None = None,
        offline_only: bool = False,
        limit: int = 100,
    ) -> list[Resource]:
        """Search the locally verified catalog without network discovery."""
        needle = query.strip().lower()
        limit = max(1, min(limit, 500))
        results: list[Resource] = []
        for resource in sorted(self.resources, key=lambda item: item.name.lower()):
            if category and resource.category.lower() != category.lower():
                continue
            if disposition and resource.disposition != disposition:
                continue
            if license_status and resource.license_status != license_status:
                continue
            if android_compatibility and resource.android_compatibility != android_compatibility:
                continue
            if offline_only and not resource.offline_capable:
                continue
            haystack = " ".join((
                resource.name,
                resource.category,
                resource.techniques,
                resource.mordecai_integration,
                resource.security_considerations,
            )).lower()
            if needle and needle not in haystack:
                continue
            results.append(resource)
            if len(results) >= limit:
                break
        return results


def default_catalogue_path() -> Path:
    return Path(__file__).resolve().parents[1] / "resources.json"


def load_catalogue(path: Path | None = None) -> Catalogue:
    raw = json.loads((path or default_catalogue_path()).read_text(encoding="utf-8"))
    resources = []
    for item in raw["resources"]:
        resources.append(Resource(
            name=item["name"], url=item["url"], category=item["category"],
            license=item["license"], license_status=item["license_status"],
            disposition=item["disposition"], priority=item["priority"],
            android_compatibility=item["android_compatibility"],
            linux_compatible=bool(item["linux_compatible"]),
            offline_capable=bool(item["offline_capable"]), footprint=item["footprint"],
            supported_os=tuple(item.get("supported_os") or []),
            supported_languages=tuple(item.get("supported_languages") or []),
            hardware_requirements=item.get("hardware_requirements", ""),
            maintenance=item.get("maintenance", ""), last_checked=item.get("last_checked", ""),
            security_considerations=item.get("security_considerations", ""),
            techniques=item.get("techniques", ""),
            mordecai_integration=item.get("mordecai_integration", ""),
        ))
    return Catalogue(resources=resources, schema_version=int(raw.get("schema_version", 1)))


def validate_catalogue(cat: Catalogue, raw: dict | None = None) -> list[str]:
    """Return vetting violations; empty list means the catalogue is sound."""
    errors: list[str] = []
    seen: set[str] = set()
    for r in cat.resources:
        if r.name in seen:
            errors.append(f"duplicate resource name: {r.name}")
        seen.add(r.name)
        if not r.url.startswith(("http://", "https://")):
            errors.append(f"{r.name}: url must be http(s)")
        if r.disposition not in DISPOSITIONS:
            errors.append(f"{r.name}: bad disposition {r.disposition!r}")
        if r.priority not in PRIORITIES:
            errors.append(f"{r.name}: bad priority {r.priority!r}")
        if r.android_compatibility not in ANDROID_COMPAT:
            errors.append(f"{r.name}: bad android_compatibility {r.android_compatibility!r}")
        if r.footprint not in FOOTPRINTS:
            errors.append(f"{r.name}: bad footprint {r.footprint!r}")
        if r.license_status not in {"verified", "unverified"}:
            errors.append(f"{r.name}: bad license_status {r.license_status!r}")
        if (r.license_status == "unverified" and r.disposition == "direct_integration"
                and r.name not in _UNVERIFIED_DIRECT_EXCEPTIONS):
            errors.append(f"{r.name}: unverified licence cannot be direct_integration")
        if r.copy_barred and r.disposition == "direct_integration" and r.name not in (
                "Universal Ctags",):
            # GPL tools may be invoked externally; they are never linked/copied.
            errors.append(f"{r.name}: copyleft licence barred from direct_integration-as-code")
        if not r.techniques.strip():
            errors.append(f"{r.name}: missing techniques/integration rationale")
    if raw is not None:
        for idx, item in enumerate(raw.get("resources", [])):
            missing = [f for f in REQUIRED_FIELDS if f not in item]
            if missing:
                errors.append(f"resources.json[{idx}]: missing fields {missing}")
    if len(cat) < 150:
        errors.append(f"catalogue suspiciously small: {len(cat)} resources (expected >=150)")
    return errors


def load_and_validate(path: Path | None = None) -> tuple[Catalogue, list[str]]:
    p = path or default_catalogue_path()
    raw = json.loads(p.read_text(encoding="utf-8"))
    cat = load_catalogue(p)
    return cat, validate_catalogue(cat, raw)
