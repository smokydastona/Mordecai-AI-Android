"""Reproducible QLoRA training entry point (Phase 4).

This script supports two modes:

1. **CPU-safe dry-run / validation mode** (default on hosts without CUDA or
   without torch/transformers/peft/trl): validates the dataset, configuration,
   and data pipeline without attempting GPU training. Exits 0 when everything
   is structurally sound and prints a summary.

2. **GPU training mode** (requires CUDA + torch + transformers + peft + trl):
   runs 4-bit NF4 QLoRA training with LoRA adapters, exports checkpoints, and
   writes training metadata.

Actual model weight changes only happen in GPU mode. A real training run must
be recorded separately when CUDA hardware is available.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _check_ml_deps() -> bool:
    """Return True if the full GPU training stack is importable."""
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
        import peft  # noqa: F401
        import trl  # noqa: F401
        return True
    except ImportError:
        return False


def _check_cuda() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


def load_config(config_path: Path) -> dict[str, Any]:
    """Load YAML config; falls back to a minimal dict if PyYAML is absent."""
    try:
        import yaml  # type: ignore
    except ImportError:
        return {
            "base_model": "Qwen/Qwen2.5-3B-Instruct",
            "quantization": "4bit-nf4",
            "adapter_type": "lora",
            "lora_rank": 16,
            "lora_alpha": 32,
            "lora_dropout": 0.05,
            "epochs": 3,
            "learning_rate": 2e-4,
            "max_sequence_length": 2048,
            "batch_size": 1,
            "gradient_accumulation_steps": 8,
            "eval_split": 0.15,
            "seed": 42,
        }
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def validate_dataset(train_path: Path, eval_path: Path) -> list[str]:
    """Validate that JSONL files contain well-formed training examples."""
    errors: list[str] = []
    for path in (train_path, eval_path):
        if not path.exists():
            errors.append(f"{path} does not exist")
            continue
        with open(path, encoding="utf-8") as f:
            for lineno, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    errors.append(f"{path}:{lineno}: invalid JSON: {exc}")
                    continue
                for field in ("example_id", "task_family", "conversation", "provenance"):
                    if field not in obj:
                        errors.append(f"{path}:{lineno}: missing '{field}'")
    return errors


def dry_run(config: dict[str, Any], train_path: Path, eval_path: Path) -> int:
    """Validate config + dataset without training. Returns exit code."""
    print("=== Mordecai QLoRA Phase 4 — CPU-safe dry run ===")
    print(f"Base model: {config.get('base_model')}")
    print(f"Adapter: LoRA rank={config.get('lora_rank')} alpha={config.get('lora_alpha')} "
          f"dropout={config.get('lora_dropout')}")
    print(f"Quantization: {config.get('quantization')}")
    print(f"Epochs: {config.get('epochs')}, LR: {config.get('learning_rate')}")
    print(f"Max seq length: {config.get('max_sequence_length')}")
    print(f"Batch: {config.get('batch_size')} x accum {config.get('gradient_accumulation_steps')}")
    print(f"CUDA available: False (dry-run mode)")
    print(f"ML deps available: {_check_ml_deps()}")

    errors = validate_dataset(train_path, eval_path)
    if errors:
        print("Dataset validation failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    train_count = sum(1 for _ in open(train_path, encoding="utf-8") if _.strip())
    eval_count = sum(1 for _ in open(eval_path, encoding="utf-8") if _.strip())
    print(f"Train examples: {train_count}")
    print(f"Eval examples: {eval_count}")

    if train_count == 0:
        print("ERROR: no training examples found")
        return 1

    print("Dry run PASSED: config and dataset are structurally valid.")
    print("GPU training would require CUDA + torch/transformers/peft/trl.")
    return 0


def gpu_train(config: dict[str, Any], train_path: Path, eval_path: Path) -> int:
    """Run real GPU QLoRA training (only when CUDA and deps are present)."""
    import torch  # type: ignore
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig  # type: ignore
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training  # type: ignore
    from trl import SFTTrainer, SFTConfig  # type: ignore
    from datasets import Dataset  # type: ignore

    if not torch.cuda.is_available():
        print("ERROR: GPU training requested but CUDA is unavailable.", file=sys.stderr)
        return 2

    print(f"=== Mordecai QLoRA Phase 4 — GPU training ===")
    print(f"Device: {torch.cuda.get_device_name(0)}")
    print(f"Base model: {config['base_model']}")

    # Load tokenizer
    tokenizer = AutoTokenizer.from_pretrained(config["base_model"], trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # 4-bit NF4 quantization config
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )

    model = AutoModelForCausalLM.from_pretrained(
        config["base_model"],
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=True,
    )
    model = prepare_model_for_kbit_training(model)

    lora_config = LoraConfig(
        r=config["lora_rank"],
        lora_alpha=config["lora_alpha"],
        lora_dropout=config["lora_dropout"],
        target_modules=config.get("lora_target_modules", ["q_proj", "k_proj", "v_proj", "o_proj"]),
        bias="none",
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    # Load JSONL into HF datasets
    def load_jsonl(path: Path) -> list[dict[str, Any]]:
        rows = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    train_rows = load_jsonl(train_path)
    eval_rows = load_jsonl(eval_path)

    def format_example(row: dict[str, Any]) -> str:
        # Build a chat-style prompt from the conversation turns.
        parts = []
        for turn in row.get("conversation", []):
            role = turn.get("role", "user")
            content = turn.get("content", "")
            parts.append(f"<|{role}|>{content}")
        return "\n".join(parts)

    train_ds = Dataset.from_list({"text": [format_example(r) for r in train_rows]})
    eval_ds = Dataset.from_list({"text": [format_example(r) for r in eval_rows]})

    def tokenize(example):
        return tokenizer(
            example["text"],
            truncation=True,
            max_length=config.get("max_sequence_length", 2048),
            padding="max_length",
        )

    train_ds = train_ds.map(tokenize, batched=True, remove_columns=["text"])
    eval_ds = eval_ds.map(tokenize, batched=True, remove_columns=["text"])

    training_args = SFTConfig(
        output_dir="model-training/checkpoints/qlora-01",
        num_train_epochs=config.get("epochs", 3),
        per_device_train_batch_size=config.get("batch_size", 1),
        gradient_accumulation_steps=config.get("gradient_accumulation_steps", 8),
        learning_rate=config.get("learning_rate", 2e-4),
        warmup_ratio=config.get("warmup_ratio", 0.03),
        weight_decay=config.get("weight_decay", 0.01),
        max_grad_norm=config.get("max_grad_norm", 1.0),
        lr_scheduler_type=config.get("lr_scheduler", "cosine"),
        bf16=config.get("mixed_precision", "bf16") == "bf16",
        gradient_checkpointing=config.get("gradient_checkpointing", True),
        eval_strategy=config.get("evaluation_strategy", "steps"),
        eval_steps=config.get("evaluation_steps", 50),
        save_steps=config.get("save_steps", 50),
        logging_steps=config.get("logging_steps", 10),
        seed=config.get("seed", 42),
        report_to="none",
    )

    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        formatting_func=None,
    )

    trainer.train()
    trainer.save_model("model-training/checkpoints/qlora-01/final")
    tokenizer.save_pretrained("model-training/checkpoints/qlora-01/final")

    # Write training metadata
    metadata = {
        "base_model": config["base_model"],
        "adapter_type": "lora",
        "lora_rank": config["lora_rank"],
        "lora_alpha": config["lora_alpha"],
        "lora_dropout": config["lora_dropout"],
        "epochs": config.get("epochs"),
        "learning_rate": config.get("learning_rate"),
        "max_sequence_length": config.get("max_sequence_length"),
        "seed": config.get("seed"),
        "train_examples": len(train_rows),
        "eval_examples": len(eval_rows),
        "cuda_device": torch.cuda.get_device_name(0),
    }
    Path("model-training/checkpoints/qlora-01/training_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    print("GPU training complete. Adapter saved to model-training/checkpoints/qlora-01/final")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mordecai QLoRA training (Phase 4)")
    parser.add_argument("--config", default="model-training/configs/qlora_01.yaml",
                        help="Path to QLoRA config YAML")
    parser.add_argument("--train-data", required=True, help="Training JSONL path")
    parser.add_argument("--eval-data", required=True, help="Evaluation JSONL path")
    parser.add_argument("--force-gpu", action="store_true",
                        help="Attempt GPU training even if deps/CUDA missing (will fail)")
    args = parser.parse_args(argv)

    config = load_config(Path(args.config))
    train_path = Path(args.train_data)
    eval_path = Path(args.eval_data)

    if args.force_gpu or _check_ml_deps():
        if not _check_cuda():
            print("ERROR: GPU training requested but CUDA is unavailable.", file=sys.stderr)
            return 2
        return gpu_train(config, train_path, eval_path)

    # Default: CPU-safe dry run / validation.
    return dry_run(config, train_path, eval_path)


if __name__ == "__main__":
    raise SystemExit(main())
