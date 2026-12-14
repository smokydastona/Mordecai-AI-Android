#!/usr/bin/env python3
"""Check pinned AndroidHarness plugin compatibility without installing or mutating plugins."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = ROOT / "androidharness-mordecai-plugin"
RECORD = PLUGIN_ROOT / "upstream-compatibility.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record or check repository-pinned AndroidHarness plugin compatibility")
    parser.add_argument("--json", action="store_true", help="emit machine-readable status")
    args = parser.parse_args(argv)

    try:
        record = json.loads(RECORD.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"compatibility record unavailable: {exc}", file=sys.stderr)
        return 2

    errors = []
    required = ("referenceUrl", "pinnedRevision", "status", "acceptedByPluginManager")
    for key in required:
        if key not in record:
            errors.append(f"missing compatibility field: {key}")
    if record.get("acceptedByPluginManager") is not False:
        errors.append("acceptedByPluginManager must remain false until live manager acceptance evidence exists")
    if record.get("status") not in {"BLOCKED", "VERIFIED"}:
        errors.append("status must be BLOCKED or VERIFIED")
    if record.get("status") == "VERIFIED" and record.get("acceptedByPluginManager") is not True:
        errors.append("VERIFIED status requires explicit acceptedByPluginManager=true")
    if record.get("acceptedByPluginManager") is False and record.get("status") != "BLOCKED":
        errors.append("unaccepted plugin-manager compatibility must remain BLOCKED")

    if not str(record.get("referenceUrl") or "").startswith("https://github.com/"):
        errors.append("referenceUrl must be an HTTPS GitHub reference")
    evidence_required = record.get("evidenceRequired")
    if not isinstance(evidence_required, list) or not evidence_required:
        errors.append("evidenceRequired must list live acceptance evidence")

    release = json.loads((PLUGIN_ROOT / "release-metadata.json").read_text(encoding="utf-8"))
    revision = str(record.get("pinnedRevision") or "")
    if str(release.get("sourceRevision") or "") != revision:
        errors.append("compatibility pinnedRevision differs from release sourceRevision")
    if not revision or revision.upper() in {"PENDING", "UNKNOWN", "UNRESOLVED"}:
        errors.append("pinnedRevision is not concrete")

    payload = {
        "status": "BLOCKED" if errors else record.get("status"),
        "referenceUrl": record.get("referenceUrl"),
        "pinnedRevision": revision,
        "acceptedByPluginManager": record.get("acceptedByPluginManager"),
        "installedPluginMutationAttempted": False,
        "errors": errors,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(json.dumps(payload, indent=2))
        if not errors:
            print("Pinned compatibility record valid; upstream/live manager acceptance remains explicitly recorded.")
    return 1 if errors or payload["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
