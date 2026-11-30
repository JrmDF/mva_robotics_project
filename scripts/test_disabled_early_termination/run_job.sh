#!/bin/bash
set -eo  pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

# Arguments : <method> <motion> <seed> [max_samples] [num_envs] [agent_config] [engine_config]
METHOD=$1
MOTION=$2
SEED=$3
MAX_SAMPLES=${4:-300000000} # 200M samples par défaut (ajuste selon ton budget temps)
NUM_ENVS=${5:-4096}
AGENT_CONFIG=${6:-"data/agents/deepmimic_humanoid_ppo_agent.yaml"}
ENGINE_CONFIG=${7:-"data/engines/newton_engine.yaml"}

ENV_CONFIG="data/envs/deepmimic_humanoid_${METHOD}_paper_${MOTION}_env.yaml"
RUN_NAME="${MOTION}_${METHOD}_seed${SEED}"
OUT_DIR="/workspace/outputs/test_disabled_early_termination/${MOTION}/${METHOD}/seed_${SEED}"
mkdir -p "$OUT_DIR"

# Sauvegarde le hash du commit Git exact dans le dossier de sortie
git rev-parse HEAD > "${OUT_DIR}/git_commit.txt"

echo "=================================================================="
echo "[$(date '+%Y-%m-%d %H:%M:%S')] START : ${RUN_NAME}"
echo "Output directory : ${OUT_DIR}"
echo "=================================================================="

PYTHONPATH="$REPO_ROOT/mimickit:$PYTHONPATH" python mimickit/run.py \
  --mode train \
  --env_config "$ENV_CONFIG" \
  --agent_config "$AGENT_CONFIG" \
  --engine_config "$ENGINE_CONFIG" \
  --num_envs "$NUM_ENVS" \
  --max_samples "$MAX_SAMPLES" \
  --rand_seed "$SEED" \
  --visualize false \
  --logger tb \
  --save_int_models true \
  --out_dir "$OUT_DIR" 2>&1 | tee "${OUT_DIR}/train.log"

echo "[$(date '+%Y-%m-%d %H:%M:%S')] DONE  : ${RUN_NAME}"