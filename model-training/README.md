# Mordecai AI Model Training Kit

This directory contains the Mordecai AI model-family training infrastructure:

- `export_dataset.py` — Reads Mordecai's actual tool-name registry, accepts reviewed
  examples, validates them, and creates grouped training/evaluation JSONL files.
- `train_qlora.py` — CUDA-based 4-bit QLoRA training with LoRA adapters (Phase 4).
- `merge_adapter.py` — Merges a trained adapter into the base model (Phase 4).
- `export_gguf.sh` — Converts and quantizes the merged model to Q4_K_M with SHA-256
  checksums (Phase 5).
- `evaluate.py` / `run_model_eval.py` — Collects inference responses and checks tool
  formatting, schemas, and behavioral expectations (Phases 5/6).
- `configs/` — Training hyperparameter configurations.
- `examples/` — Starter reviewed training examples.
- `evaluation/` — Held-out evaluation cases.
- `tools/export_tool_schema.py` — Canonical tool-schema exporter (Phase 2).

## Model family

| Model      | Identifier      | Purpose                                     |
|------------|-----------------|---------------------------------------------|
| Lumina     | mordecai-lumina | Lightweight conversation, commands, automation |
| Omnis      | mordecai-omnis  | General-purpose reasoning, tool orchestration |
| Caelum     | mordecai-caelum | Advanced coding, debugging, engineering       |
| Spectrum   | mordecai-spectrum | Multimodal vision, screen analysis          |
| Neuralis   | mordecai-neuralis | Cloud inference, complex workloads         |

## Status

This kit supports deterministic offline export, validation, and evaluation.
Actual GPU fine-tuning runs require CUDA hardware and are recorded separately.
