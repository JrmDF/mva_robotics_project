#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

SEEDS=(0 1 2)
MAX_SAMPLES=${1:-400000000}

for SEED in "${SEEDS[@]}"; do
  bash "${SCRIPT_DIR}/run_job.sh" "rsi" "sideflip" "$SEED" "$MAX_SAMPLES"
done

for SEED in "${SEEDS[@]}"; do
  bash "${SCRIPT_DIR}/run_job.sh" "rc" "sideflip" "$SEED" "$MAX_SAMPLES"
done