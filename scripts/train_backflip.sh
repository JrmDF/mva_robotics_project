#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

SEEDS=(0 1 2)
MAX_SAMPLES=${1:-400000000}

for SEED in "${SEEDS[@]}"; do
  bash "${SCRIPT_DIR}/run_job.sh" "rsi" "backflip" "$SEED" "data/envs/deepmimic_humanoid_rsi_backflip_env.yaml" "$MAX_SAMPLES"
done

for SEED in "${SEEDS[@]}"; do
  bash "${SCRIPT_DIR}/run_job.sh" "rc" "backflip" "$SEED" "data/envs/deepmimic_humanoid_rc_backflip_env.yaml" "$MAX_SAMPLES"
done