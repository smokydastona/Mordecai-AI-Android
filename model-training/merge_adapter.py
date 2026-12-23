"""Merge a trained LoRA adapter into the base model (Phase 4).

Supports CPU-safe validation mode when GPU/ML deps are unavailable, and real
GPU merge+export when CUDA + transformers + peft are present.

Usage:
    python model-training/merge_adapter.py \
        --adapter model-training/checkpoints/qlora-01/final \
        --base-model Qwen/Qwen2.5-3B-Instruct \
        --output model-training/merged/mordecai-omnis-merged
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _check_deps() -> bool:
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
        import peft  # noqa: F401
        return True
    except ImportError:
        return False


def _check_cuda() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


def validate_adapter(adapter_path: Path) -> list[str]:
    """Validate that an adapter directory contains required files."""
    errors: list[str] = []
    if not adapter_path.exists():
        return [f"Adapter path {adapter_path} does not exist"]
    required = ["adapter_config.json", "adapter_model.safetensors"]
    for fname in required:
        if not (adapter_path / fname).exists():
            errors.append(f"Missing adapter file: {fname}")
    return errors


def dry_run(adapter_path: Path, base_model: str, output: Path) -> int:
    print("=== Mordecai QLoRA Phase 4 — Adapter merge dry run ===")
    print(f"Adapter: {adapter_path}")
    print(f"Base model: {base_model}")
    print(f"Output: {output}")
    print(f"ML deps available: {_check_deps()}")
    print(f"CUDA available: False (dry-run mode)")

    errors = validate_adapter(adapter_path)
    if errors:
        print("Adapter validation failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    output.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "adapter": str(adapter_path),
        "base_model": base_model,
        "output": str(output),
        "status": "validated_dry_run",
        "note": "Real merge requires CUDA + transformers + peft.",
    }
    (output.parent / "merge_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    print("Dry run PASSED: adapter structure is valid for merging.")
    return 0


def gpu_merge(adapter_path: Path, base_model: str, output: Path) -> int:
    import torch  # type: ignore
    from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore
    from peft import PeftModel  # type: ignore

    if not torch.cuda.is_available():
        print("ERROR: GPU merge requested but CUDA is unavailable.", file=sys.stderr)
        return 2

    print(f"=== Mordecai QLoRA Phase 4 — GPU adapter merge ===")
    print(f"Base model: {base_model}")
    print(f"Adapter: {adapter_path}")
    print(f"Output: {output}")

    tokenizer = AutoTokenizer.from_pretrained(base_model, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        trust_remote_code=True,
    )
    model = PeftModel.from_pretrained(model, str(adapter_path))
    merged = model.merge_and_unload()

    output.mkdir(parents=True, exist_ok=True)
    merged.save_pretrained(str(output))
    tokenizer.save_pretrained(str(output))

    metadata = {
        "base_model": base_model,
        "adapter": str(adapter_path),
        "output": str(output),
        "status": "merged",
    }
    (output / "merge_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Merged model saved to {output}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge LoRA adapter into base model (Phase 4)")
    parser.add_argument("--adapter", required=True, help="Path to trained LoRA adapter")
    parser.add_argument("--base-model", required=True, help="Base model name or path")
    parser.add_argument("--output", required=True, help="Output merged model directory")
    parser.add_argument("--force-gpu", action="store_true",
                        help="Attempt GPU merge even if deps/CUDA missing (will fail)")
    args = parser.parse_args(argv)

    adapter_path = Path(args.adapter)
    output = Path(args.output)

    if args.force_gpu or _check_deps():
        if not _check_cuda():
            print("ERROR: GPU merge requested but CUDA is unavailable.", file=sys.stderr)
            return 2
        return gpu_merge(adapter_path, args.base_model, output)

    return dry_run(adapter_path, args.base_model, output)


if __name__ == "__main__":
    raise SystemExit(main())
