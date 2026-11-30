#!/usr/bin/env bash
# =============================================================================
# Re-evaluates saved spinkick checkpoints with a random start time and early
# termination ON at test time (stock MimicKit test behaviour), without retraining.
# Training is unaffected by the test settings, so evaluating the int_models/
# checkpoints gives the learning curve under this protocol.
#
# For every run in $ROOT/<cond>/seed<k>/ it evaluates int_models/model_*.pt if
# present, otherwise only model.pt, and appends one line per checkpoint to $OUT:
#   cond,seed,iter,samples,mean_return,normalized_return,mean_ep_len,episodes
# (samples = iter * NUM_ENVS_TRAIN * STEPS_PER_ITER; model.pt gets iter = -1;
#  normalized_return = mean_return / (10 s * 30 Hz) = mean_return / 300)
#
# Usage (on the GPU pod, mimickit env active):
#   bash scripts/eval_spinkick_randstart_et.sh
#   CONDS="frsi" SEEDS="0" bash scripts/eval_spinkick_randstart_et.sh   # quick check
# =============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

ROOT="${ROOT:-output/rsi_spinkick}"
CONDS="${CONDS:-frsi rsi norsi}"
SEEDS="${SEEDS:-0 1 2}"
NUM_ENVS="${NUM_ENVS:-4096}"          # envs used for testing
TEST_EPISODES="${TEST_EPISODES:-4096}" # >= 1 episode per env, like the periodic tests during training
NUM_ENVS_TRAIN="${NUM_ENVS_TRAIN:-4096}"
STEPS_PER_ITER="${STEPS_PER_ITER:-32}"
HORIZON_STEPS="${HORIZON_STEPS:-300}"
OUT="${OUT:-$ROOT/eval_randstart_et.csv}"

# Override for other motions, e.g. ENV_CONFIG=data/envs/deepmimic_humanoid_sideflip_test_randstart_et_env.yaml
ENV_CONFIG="${ENV_CONFIG:-data/envs/deepmimic_humanoid_spinkick_test_randstart_et_env.yaml}"
AGENT_CONFIG="data/agents/deepmimic_humanoid_ppo_agent.yaml"
ENGINE_CONFIG="data/engines/isaac_gym_engine.yaml"

[ -f "$OUT" ] || echo "cond,seed,iter,samples,mean_return,normalized_return,mean_ep_len,episodes" > "$OUT"

eval_one() {
    local cond=$1 seed=$2 model=$3 iter=$4
    local log
    log=$(python mimickit/run.py --mode test \
            --engine_config "$ENGINE_CONFIG" \
            --env_config "$ENV_CONFIG" \
            --agent_config "$AGENT_CONFIG" \
            --model_file "$model" \
            --num_envs "$NUM_ENVS" \
            --test_episodes "$TEST_EPISODES" \
            --rand_seed "$seed" \
            --visualize false 2>&1) || { echo "FAILED: $model"; echo "$log" | tail -20; return 1; }

    local ret len eps
    ret=$(echo "$log" | sed -n 's/.*Mean Return: \([^ ]*\).*/\1/p' | tail -1)
    len=$(echo "$log" | sed -n 's/.*Mean Episode Length: \([^ ]*\).*/\1/p' | tail -1)
    eps=$(echo "$log" | sed -n 's/.*Episodes: \([^ ]*\).*/\1/p' | tail -1)
    [ -n "$ret" ] || { echo "No 'Mean Return' in output for $model"; echo "$log" | tail -20; return 1; }

    local samples=-1
    [ "$iter" -ge 0 ] && samples=$(( iter * NUM_ENVS_TRAIN * STEPS_PER_ITER ))
    local norm
    norm=$(python -c "print(${ret} / ${HORIZON_STEPS})")

    echo "$cond,$seed,$iter,$samples,$ret,$norm,$len,$eps" >> "$OUT"
    echo "[$(date '+%T')] $cond seed$seed iter=$iter  norm_return=$norm  ep_len=$len  episodes=$eps"
}

for cond in $CONDS; do
    for seed in $SEEDS; do
        run_dir="$ROOT/$cond/seed$seed"
        [ -d "$run_dir" ] || { echo "skip $run_dir (missing)"; continue; }

        if compgen -G "$run_dir/int_models/model_*.pt" > /dev/null; then
            for m in "$run_dir"/int_models/model_*.pt; do
                it=$(basename "$m" .pt); it=$((10#${it#model_}))
                eval_one "$cond" "$seed" "$m" "$it"
            done
        elif [ -f "$run_dir/model.pt" ]; then
            eval_one "$cond" "$seed" "$run_dir/model.pt" -1
        else
            echo "skip $run_dir (no checkpoint)"
        fi
    done
done

echo "Results: $OUT"
