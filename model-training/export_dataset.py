"""Mordecai reviewed training dataset exporter (Phase 3).

Reads reviewed examples from a source directory, validates them against
`dataset_schema.json`, scrubs secrets, removes duplicates, and emits grouped
training/evaluation JSONL files with leakage-controlled splits.

Usage:
    python model-training/export_dataset.py \
        --source examples/ \
        --train-out examples/train.jsonl \
        --eval-out examples/eval.jsonl \
        --eval-split 0.15 \
        --seed 42
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path
from typing import Any


# Basic secret patterns to detect and scrub in training examples.
SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|token|password|credential)\s*[:=]\s*['\"]?[A-Za-z0-9+/=]{8,}", re.IGNORECASE),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{36,}"),
    re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----"),
]


def load_schema(schema_path: str | Path) -> dict[str, Any]:
    with open(schema_path, encoding="utf-8") as f:
        return json.load(f)


def validate_example(example: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """Lightweight structural validation. Returns a list of error strings."""
    errors: list[str] = []

    required = schema.get("required", [])
    for field in required:
        if field not in example:
            errors.append(f"missing required field '{field}'")

    conv = example.get("conversation")
    if not isinstance(conv, list) or not conv:
        errors.append("'conversation' must be a non-empty list")
    else:
        for i, turn in enumerate(conv):
            if not isinstance(turn, dict):
                errors.append(f"conversation[{i}] must be an object")
                continue
            if turn.get("role") not in ("user", "assistant", "tool"):
                errors.append(f"conversation[{i}]: invalid role '{turn.get('role')}'")
            if "content" not in turn:
                errors.append(f"conversation[{i}]: missing 'content'")

    provenance = example.get("provenance")
    if not isinstance(provenance, dict):
        errors.append("'provenance' must be an object")
    else:
        for pfield in ("repository", "revision", "task_path"):
            if pfield not in provenance:
                errors.append(f"'provenance' missing '{pfield}'")

    review_status = example.get("review_status")
    if review_status not in ("approved", "pending", "rejected"):
        errors.append("'review_status' must be one of: pending, approved, rejected")

    return errors


def scrub_text(text: str) -> str:
    """Redact potential secret values in text."""
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def scrub_example(example: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of the example with secrets scrubbed."""
    import copy

    cleaned = copy.deepcopy(example)
    secrets_found = False

    conv = cleaned.get("conversation", [])
    for turn in conv:
        if isinstance(turn, dict):
            content = turn.get("content", "")
            if isinstance(content, str):
                scrubbed = scrub_text(content)
                if scrubbed != content:
                    secrets_found = True
                    turn["content"] = scrubbed
            tool_calls = turn.get("tool_calls")
            if isinstance(tool_calls, list):
                for tc in tool_calls:
                    if isinstance(tc, dict):
                        args = tc.get("arguments")
                        if isinstance(args, dict):
                            scrubbed_args = {
                                k: scrub_text(str(v)) if isinstance(v, str) else v
                                for k, v in args.items()
                            }
                            if scrubbed_args != args:
                                secrets_found = True
                                tc["arguments"] = scrubbed_args

    cleaned["secrets_scrubbed"] = secrets_found or cleaned.get("secrets_scrubbed", False)
    return cleaned


def example_hash(example: dict[str, Any]) -> str:
    """Stable hash for duplicate detection (excluding review-only fields)."""
    payload = {
        "task_family": example.get("task_family"),
        "conversation": example.get("conversation"),
        "provenance": example.get("provenance"),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def split_train_eval(
    examples: list[dict[str, Any]],
    eval_split: float,
    seed: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split into train/eval groups, keeping examples from the same
    task/revision together to prevent leakage."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for ex in examples:
        key = (
            ex.get("provenance", {}).get("repository", ""),
            ex.get("provenance", {}).get("revision", ""),
            ex.get("provenance", {}).get("task_path", ""),
        )
        grouped.setdefault(key, []).append(ex)

    keys = list(grouped.keys())
    rng = random.Random(seed)
    rng.shuffle(keys)

    eval_count = max(1, int(len(keys) * eval_split)) if keys else 0
    eval_keys = set(keys[:eval_count])

    train: list[dict[str, Any]] = []
    eval_: list[dict[str, Any]] = []
    for key in keys:
        target = eval_ if key in eval_keys else train
        target.extend(grouped[key])

    return train, eval_


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export reviewed Mordecai training/evaluation dataset"
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Directory containing reviewed example JSON files",
    )
    parser.add_argument(
        "--schema",
        default="dataset_schema.json",
        help="Path to dataset_schema.json",
    )
    parser.add_argument(
        "--train-out",
        required=True,
        help="Output training JSONL path",
    )
    parser.add_argument(
        "--eval-out",
        required=True,
        help="Output evaluation JSONL path",
    )
    parser.add_argument(
        "--eval-split",
        type=float,
        default=0.15,
        help="Fraction of groups reserved for evaluation (0.0-1.0)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible splits",
    )
    parser.add_argument(
        "--reject-unapproved",
        action="store_true",
        default=True,
        help="Skip examples whose review_status is not 'approved'",
    )
    args = parser.parse_args(argv)

    source = Path(args.source)
    if not source.is_dir():
        print(f"ERROR: source directory not found: {source}", file=sys.stderr)
        return 2

    schema = load_schema(args.schema)

    examples: list[dict[str, Any]] = []
    skipped = 0
    duplicates_removed = 0
    seen_hashes: set[str] = set()

    for json_file in sorted(source.glob("*.json")):
        try:
            data = json.loads(json_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"WARNING: skipping invalid JSON {json_file}: {exc}", file=sys.stderr)
            skipped += 1
            continue

        errors = validate_example(data, schema)
        if errors:
            print(f"WARNING: skipping {json_file}: {'; '.join(errors)}", file=sys.stderr)
            skipped += 1
            continue

        if args.reject_unapproved and data.get("review_status") != "approved":
            skipped += 1
            continue

        # Duplicate detection by content hash.
        h = example_hash(data)
        if h in seen_hashes:
            duplicates_removed += 1
            continue
        seen_hashes.add(h)

        cleaned = scrub_example(data)
        examples.append(cleaned)

    train, eval_ = split_train_eval(examples, args.eval_split, args.seed)

    def write_jsonl(path: Path, items: list[dict[str, Any]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n")

    write_jsonl(Path(args.train_out), train)
    write_jsonl(Path(args.eval_out), eval_)

    print(f"Exported {len(train)} train + {len(eval_)} eval examples")
    print(f"  skipped (invalid/unapproved): {skipped}")
    print(f"  duplicates removed: {duplicates_removed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
