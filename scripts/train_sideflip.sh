#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

SEEDS=(0 1 2)
MAX_SAMPLES=${1:-200000000}

for SEED in "${SEEDS[@]}"; do
  bash "${SCRIPT_DIR}/run_job.sh" "rsi" "sideflip" "$SEED" "data/envs/deepmimic_humanoid_rsi_sideflip_env.yaml" "$MAX_SAMPLES"
done

for SEED in "${SEEDS[@]}"; do
  bash "${SCRIPT_DIR}/run_job.sh" "rc" "sideflip" "$SEED" "data/envs/deepmimic_humanoid_rc_sideflip_env.yaml" "$MAX_SAMPLES"
done