"""CLI for the engineering subsystem: ``python -m mordecai.engineering``."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def _print(obj) -> None:
    # stdout remains stable JSON for pipes, scripts, and machine-readable output.
    print(json.dumps(obj, indent=2, default=str))


def _announce(command: str, decorated: bool) -> None:
    """Emit optional Lantern & Iron decoration without contaminating stdout."""
    if not decorated or not sys.stderr.isatty() or "NO_COLOR" in os.environ:
        return
    sys.stderr.write(f"\033[38;5;179m[lantern] {command}\033[0m\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mordecai-plugin")
    parser.add_argument(
        "--decorated",
        action="store_true",
        help="emit optional Lantern & Iron status decoration to stderr; stdout stays JSON",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_idx = sub.add_parser("index", help="build/show repository index")
    p_idx.add_argument("--root", type=Path, default=Path("."))
    p_idx.add_argument("--cache", type=Path, default=Path(".harness/repo-index.json"))

    p_ctx = sub.add_parser("context", help="select context files for a task")
    p_ctx.add_argument("task")
    p_ctx.add_argument("--root", type=Path, default=Path("."))
    p_ctx.add_argument("--cache", type=Path, default=Path(".harness/repo-index.json"))
    p_ctx.add_argument("--budget", type=int, default=12000)
    p_ctx.add_argument("--seed", action="append", default=[])
    p_ctx.add_argument("--full-text", action="store_true", help="include file text excerpts")

    p_cat = sub.add_parser("catalogue", help="validate/show resource catalogue")
    p_cat.add_argument("--disposition")
    p_cat.add_argument("--category")

    sub.add_parser("sandbox-probe", help="report isolation backends on this host")
    sub.add_parser("discovery", help="staleness report + experiment proposals (propose-only)")

    args = parser.parse_args(argv)
    _announce(args.command, args.decorated)

    if args.command == "index":
        from mordecai.engineering.repo_intel import build_index
        idx, stats = build_index(args.root, cache_path=args.cache)
        _print({"stats": stats, "summary": idx.summary()})
        return 0
    if args.command == "context":
        from mordecai.engineering.repo_intel import build_index
        root = args.root.resolve()
        idx, _ = build_index(root, cache_path=args.cache)
        packed = idx.select_context(root, args.task, budget_chars=args.budget,
                                    seed_files=args.seed or None)
        if not args.full_text:
            for item in packed:
                item.pop("text", None)
        _print(packed)
        return 0
    if args.command == "catalogue":
        from mordecai.engineering.catalogue import load_and_validate
        cat, errors = load_and_validate()
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
        items = cat.resources
        if args.disposition:
            items = cat.by_disposition(args.disposition)
        if args.category:
            items = cat.by_category(args.category)
        _print({"count": len(items), "resources": [r.to_dict() for r in items]})
        return 0
    if args.command == "sandbox-probe":
        from mordecai.engineering.sandbox import isolation_status
        _print(isolation_status())
        return 0
    if args.command == "discovery":
        from mordecai.engineering.catalogue import load_catalogue
        from mordecai.engineering.discovery import build_report
        _print(build_report(load_catalogue()).to_dict())
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
