#!/usr/bin/env bash
# =============================================================================
# RSI ablation on the backflip: trains DeepMimic (MimicKit, PPO, Isaac Gym)
# with and without reference state initialization, for several random seeds.
#
#   norsi : every episode starts at t = 0           (data/envs/..._backflip_norsi_env.yaml)
#   rsi   : episode start time t ~ U(0, motion len) (data/envs/..._backflip_rsi_env.yaml)
#
# Both conditions are evaluated identically (test episodes always start at t = 0,
# see `test_rand_reset` in the env configs), so their Test_* curves are comparable.
#
# Runs are executed one after another, interleaved by seed (seed0: norsi, rsi;
# seed1: norsi, rsi; ...), so partial results always contain both conditions.
# Finished runs (marked by a DONE file) are skipped, so the script can simply be
# re-launched after an interruption; an unfinished run is restarted from scratch.
#
# Usage (on the GPU pod, from anywhere, inside tmux):
#   source /workspace/miniforge3/etc/profile.d/conda.sh && conda activate mimickit
#   bash scripts/run_rsi_experiment.sh
#
# Options via environment variables (defaults in brackets):
#   SEEDS        ["0 1 2"]
#   CONDS        ["norsi rsi"]
#   MAX_SAMPLES  [150000000]   env steps per run; adjust after timing the first run
#   NUM_ENVS     [4096]
#   OUT_ROOT     [output/rsi_backflip]
#   DRY_RUN      [0]           1 = only print the commands
# Example: SEEDS="0" MAX_SAMPLES=2000000 bash scripts/run_rsi_experiment.sh
# =============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

SEEDS="${SEEDS:-0 1 2}"
CONDS="${CONDS:-norsi rsi}"
MAX_SAMPLES="${MAX_SAMPLES:-150000000}"
NUM_ENVS="${NUM_ENVS:-4096}"
OUT_ROOT="${OUT_ROOT:-output/rsi_backflip}"
DRY_RUN="${DRY_RUN:-0}"

log() { printf '\033[1;34m[%s]\033[0m %s\n' "$(date '+%F %T')" "$*"; }

for cond in $CONDS; do
    arg_file="args/deepmimic_humanoid_backflip_${cond}_args.txt"
    [ -f "$arg_file" ] || { echo "Unknown condition '$cond' (missing $arg_file)"; exit 1; }
done

if [ "$DRY_RUN" != "1" ]; then
    python -c "import isaacgym, torch; assert torch.cuda.is_available()" 2>/dev/null || {
        echo "Isaac Gym / CUDA not available. Activate the env first:"
        echo "  source /workspace/miniforge3/etc/profile.d/conda.sh && conda activate mimickit"
        exit 1
    }
    [ -f data/motions/humanoid/humanoid_backflip.pkl ] || {
        echo "Backflip motion missing: run scripts/runpod/setup_runpod.sh first."; exit 1; }
fi

log "seeds=[$SEEDS] conds=[$CONDS] max_samples=$MAX_SAMPLES num_envs=$NUM_ENVS out=$OUT_ROOT"

for seed in $SEEDS; do
    for cond in $CONDS; do
        out_dir="$OUT_ROOT/$cond/seed$seed"
        if [ -f "$out_dir/DONE" ]; then
            log "skip $cond seed$seed (already done)"
            continue
        fi

        cmd=(python mimickit/run.py
             --arg_file "args/deepmimic_humanoid_backflip_${cond}_args.txt"
             --mode train
             --rand_seed "$seed"
             --num_envs "$NUM_ENVS"
             --max_samples "$MAX_SAMPLES"
             --out_dir "$out_dir"
             --logger tb
             --save_int_models true
             --visualize false)

        if [ "$DRY_RUN" = "1" ]; then
            echo "${cmd[*]}"
            continue
        fi

        if [ -d "$out_dir" ]; then
            log "found unfinished run in $out_dir, restarting it from scratch"
            rm -rf "$out_dir"
        fi
        mkdir -p "$out_dir"
        {
            echo "condition:   $cond"
            echo "seed:        $seed"
            echo "max_samples: $MAX_SAMPLES"
            echo "num_envs:    $NUM_ENVS"
            echo "git commit:  $(git rev-parse HEAD 2>/dev/null || echo unknown)$(git diff --quiet 2>/dev/null || echo ' (dirty)')"
            echo "gpu:         $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1)"
            echo "started:     $(date '+%F %T')"
            echo "command:     ${cmd[*]}"
        } > "$out_dir/run_info.txt"

        log "start $cond seed$seed -> $out_dir"
        start=$(date +%s)
        if "${cmd[@]}" 2>&1 | tee "$out_dir/stdout.log"; then
            mins=$(( ($(date +%s) - start) / 60 ))
            echo "finished:    $(date '+%F %T') (${mins} min)" >> "$out_dir/run_info.txt"
            touch "$out_dir/DONE"
            log "done  $cond seed$seed in ${mins} min"
        else
            log "FAILED $cond seed$seed, see $out_dir/stdout.log"
            exit 1
        fi
    done
done

log "all runs finished. Copy results to your laptop with e.g.:"
echo "  rsync -avz -e 'ssh -p <port> -i ~/.ssh/id_ed25519_runpod' root@<ip>:$REPO_DIR/$OUT_ROOT ./output/"
echo "  (or scp -r -P <port> ...). Then: python scripts/plot_rsi_results.py --root $OUT_ROOT"
