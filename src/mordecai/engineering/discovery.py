"""Phase 10 -- continuous learning & resource discovery (propose-only).

Turns catalogue staleness and remote-maintenance signals into *experiment
proposals*. Invariants:
* Untrusted upstream data (repo descriptions, READMEs, retrieved docs) is
  data, never instructions -- this module has no instruction channel.
* Nothing is auto-promoted: a proposal only becomes a change after the
  Phase 1 vetting rules pass and Phase 7 verification executes.
* Reproducible experiments are emitted as concrete check lists, not prose.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from mordecai.engineering.catalogue import Catalogue, Resource


@dataclass
class ExperimentProposal:
    proposal_id: str
    resource: str
    rationale: str
    steps: list[str]
    risk: str
    auto_promote: bool = False  # hard-coded False by construction

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def staleness_days(resource: Resource, *, today: datetime | None = None) -> int | None:
    try:
        checked = datetime.fromisoformat(resource.last_checked.replace("Z", "+00:00"))
    except ValueError:
        return None
    now = today or datetime.now(UTC)
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=UTC)
    return (now - checked).days


def find_stale(cat: Catalogue, *, max_age_days: int = 180,
               today: datetime | None = None) -> list[Resource]:
    stale = []
    for r in cat.resources:
        age = staleness_days(r, today=today)
        if age is None or age > max_age_days:
            stale.append(r)
    return stale


def propose_experiments(cat: Catalogue, *, remote_signals: dict[str, dict] | None = None,
                        today: datetime | None = None) -> list[ExperimentProposal]:
    """Propose re-vetting experiments for stale / upstream-changed resources."""
    signals = remote_signals or {}
    proposals: list[ExperimentProposal] = []
    for r in cat.resources:
        sig = signals.get(r.name, {})
        reasons: list[str] = []
        age = staleness_days(r, today=today)
        if age is None or age > 180:
            reasons.append(f"catalogue entry stale/undated (age={age})")
        if sig.get("archived"):
            reasons.append("upstream repository is ARCHIVED")
        if sig.get("license_matches") is False:
            reasons.append(f"upstream licence changed: {sig.get('upstream_spdx')}")
        if not reasons:
            continue
        steps = [
            f"Re-check LICENSE upstream for {r.name} ({r.url}); record SPDX id and date.",
            "Re-run: python scripts/audit_resources.py --remote (report only).",
            "If technique still relevant, draft a minimal experiment branch-free on main "
            "with a Phase 7 benchmark case before any integration.",
            "Require verification evidence (test_execution or benchmark) + human approval "
            "before changing disposition.",
        ]
        proposals.append(ExperimentProposal(
            proposal_id=f"exp-{r.name.lower().replace(' ', '-').replace('/', '-')}",
            resource=r.name,
            rationale="; ".join(reasons),
            steps=steps,
            risk=("high - upstream archived or licence changed; do not integrate"
                  if (sig.get("archived") or sig.get("license_matches") is False)
                  else "low - staleness re-check only"),
        ))
    return proposals


@dataclass
class DiscoveryReport:
    stale_count: int
    proposals: list[ExperimentProposal] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"stale_count": self.stale_count, "auto_promote": False,
                "proposals": [p.to_dict() for p in self.proposals]}


def build_report(cat: Catalogue, *, remote_signals: dict[str, dict] | None = None,
                 today: datetime | None = None) -> DiscoveryReport:
    stale = find_stale(cat, today=today)
    return DiscoveryReport(stale_count=len(stale),
                           proposals=propose_experiments(cat, remote_signals=remote_signals, today=today))
