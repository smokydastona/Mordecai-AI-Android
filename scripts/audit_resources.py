#!/usr/bin/env python3
"""Phase 1/10 audit tool for the engineering resource catalogue.

Local mode (default): validate schema/vetting rules offline.
Remote mode (``--remote``): for github.com entries, query the GitHub API
for the upstream ``license.spdx_id`` and ``pushed_at`` and print a drift
report. This tool NEVER rewrites the catalogue or promotes a resource:
promotion requires a human-reviewed commit after re-vetting. Untrusted
upstream data is treated as data, never as instructions.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mordecai.engineering.catalogue import load_and_validate  # noqa: E402


def remote_report(cat, limit: int | None = None) -> list[dict]:
    rows = []
    for r in cat.resources:
        if limit is not None and len(rows) >= limit:
            break
        if "github.com/" not in r.url:
            continue
        slug = r.url.split("github.com/", 1)[1].strip("/")
        if slug.count("/") != 1:
            continue
        req = urllib.request.Request(
            f"https://api.github.com/repos/{slug}",
            headers={"User-Agent": "mordecai-resource-audit", "Accept": "application/vnd.github+json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310 - fixed api host
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            rows.append({"name": r.name, "error": str(exc)[:200]})
            continue
        upstream_license = (data.get("license") or {}).get("spdx_id")
        rows.append({
            "name": r.name,
            "catalogue_license": r.license,
            "upstream_spdx": upstream_license,
            "license_matches": upstream_license is not None and upstream_license.split("-")[0] in r.license,
            "pushed_at": data.get("pushed_at"),
            "archived": data.get("archived"),
            "open_issues": data.get("open_issues_count"),
        })
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote", action="store_true", help="query GitHub API (report only)")
    parser.add_argument("--limit", type=int, default=None, help="max remote entries")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    cat, errors = load_and_validate()
    print(f"resources: {len(cat)}  dispositions: "
          + ", ".join(f"{d}={len(cat.by_disposition(d))}" for d in
                      ("direct_integration", "selective_adaptation", "research_only", "rejected")))
    if errors:
        print("VETTING VIOLATIONS:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("catalogue vetting: PASS (schema, licence-status and copyleft rules)")
    if not args.remote:
        return 0
    rows = remote_report(cat, args.limit)
    mismatches = [r for r in rows if r.get("license_matches") is False]
    failures = [r for r in rows if "error" in r]
    print(f"remote: {len(rows)} checked, {len(mismatches)} licence mismatches, {len(failures)} fetch errors")
    for r in mismatches:
        print(f"  MISMATCH {r['name']}: catalogue={r['catalogue_license']} upstream={r['upstream_spdx']}")
    if args.json_out:
        args.json_out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
