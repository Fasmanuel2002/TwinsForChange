#!/usr/bin/env bash
# Session setup for the fine-tuning work (see CLAUDE.md).
set -euo pipefail
cd "$(dirname "$0")"
# --inexact keeps packages installed outside the lockfile (e.g. ipykernel).
# On an Intel Mac the torch-based packages are skipped (no torch>=2.6 wheels).
uv sync --group finetune --inexact
csv="data/fine_tuning/en_yo_parallel.csv"
if [[ -f "$csv" ]]; then
  echo "Dataset found: $csv ($(($(wc -l < "$csv") - 1)) rows)"
else
  echo "Dataset missing: $csv (run the translator step first)" >&2
  exit 1
fi
