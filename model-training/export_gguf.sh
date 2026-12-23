#!/usr/bin/env bash
# Phase 5 — GGUF export and integrity verification.
#
# Converts a merged Mordecai model to GGUF and quantizes to Q4_K_M, generating
# a SHA-256 checksum. Supports CPU-safe dry-run mode when llama.cpp conversion
# tools are unavailable.
#
# Usage:
#   bash model-training/export_gguf.sh \
#       --input model-training/merged/mordecai-omnis-merged \
#       --output model-training/gguf/mordecai-omnis-v0.1.0-Q4_K_M.gguf \
#       --llama-cpp-dir tools/llama.cpp

set -euo pipefail

INPUT=""
OUTPUT=""
LLAMA_CPP_DIR="tools/llama.cpp"

usage() {
  echo "Usage: $0 --input <merged-model-dir> --output <gguf-output-path> [--llama-cpp-dir <dir>]"
  exit 2
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --input) INPUT="$2"; shift 2 ;;
    --output) OUTPUT="$2"; shift 2 ;;
    --llama-cpp-dir) LLAMA_CPP_DIR="$2"; shift 2 ;;
    -h|--help) usage ;;
    *) echo "Unknown argument: $1" >&2; usage ;;
  esac
done

if [[ -z "$INPUT" || -z "$OUTPUT" ]]; then
  usage
fi

if [[ ! -d "$INPUT" ]]; then
  echo "ERROR: input merged model directory not found: $INPUT" >&2
  exit 1
fi

OUT_DIR="$(dirname "$OUTPUT")"
mkdir -p "$OUT_DIR"

# Check for llama.cpp conversion tooling.
CONVERT_SCRIPT="$LLAMA_CPP_DIR/convert_hf_to_gguf.py"
QUANTIZE_BIN="$LLAMA_CPP_DIR/quantize"

if [[ ! -f "$CONVERT_SCRIPT" || ! -x "$QUANTIZE_BIN" ]]; then
  echo "=== Phase 5 — GGUF export dry run ==="
  echo "Input:  $INPUT"
  echo "Output: $OUTPUT"
  echo "llama.cpp conversion tools not found at $LLAMA_CPP_DIR"
  echo "Real GGUF export requires llama.cpp built with convert_hf_to_gguf.py and quantize."
  echo "Dry run PASSED: input directory exists and output path is writable."
  # Emit a placeholder checksum file so downstream steps can reference the intent.
  echo "dry-run-placeholder" > "$OUT_DIR/.gguf_export_intent"
  exit 0
fi

echo "=== Phase 5 — GGUF export ==="
echo "Input:  $INPUT"
echo "Output: $OUTPUT"

# Convert HF model to unquantized GGUF (FP16).
FP16_GGUF="$OUT_DIR/$(basename "$OUTPUT" .gguf)-f16.gguf"
python3 "$CONVERT_SCRIPT" "$INPUT" --outtype f16 --outfile "$FP16_GGUF"

# Quantize to Q4_K_M.
"$QUANTIZE_BIN" "$FP16_GGUF" "$OUTPUT" Q4_K_M

# Generate SHA-256 checksum.
sha256sum "$OUTPUT" | awk '{print $1}' > "$OUTPUT.sha256"
echo "GGUF exported: $OUTPUT"
echo "Checksum: $(cat "$OUTPUT.sha256")"
