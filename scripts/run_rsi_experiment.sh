#!/usr/bin/env bash
# =============================================================================
# RSI ablation (DeepMimic paper, Sec. 10.4 / Table 5) with MimicKit + Isaac Gym:
# trains the same motion with and without reference state initialization,
# for several random seeds.
#
#   norsi : training episodes always start at t = 0            ("ET" column in Table 5)
#   rsi   : training episodes start at t ~ U(0, motion length) ("RSI + ET" column)
#   frsi  : failure-prioritized RSI (extension, envs/adaptive_rsi.py): start phases with
#           a high early-termination rate are sampled more often. Not run by default:
#           CONDS="frsi" bash scripts/run_rsi_experiment.sh   (same OUT_ROOT -> same plots)
#
# Both conditions are evaluated with the paper's ablation protocol (fixed start at
# t = 0, early termination disabled), see the test_* keys in the env configs.
#
# Jobs are ordered seed by seed (seed0: norsi, rsi; seed1: ...), so partial results
# always contain both conditions. With PARALLEL=2 the two conditions of a seed share
# the GPU (measured ~1.4x more total throughput than sequential on an RTX 4090).
# Finished runs (DONE file) are skipped, so the script can simply be re-launched
# after an interruption; an unfinished run is restarted from scratch.
#
# Usage (on the GPU pod, inside tmux):
#   source ~/miniforge3/etc/profile.d/conda.sh && conda activate mimickit
#   bash scripts/run_rsi_experiment.sh
#
# Options via environment variables (defaults in brackets):
#   MOTION          [spinkick]   uses args/deepmimic_humanoid_${MOTION}_${cond}_args.txt
#   SEEDS           ["0 1 2"]
#   CONDS           ["norsi rsi"]   (add/use "frsi" for the extension)
#   MAX_SAMPLES     [300000000]  env steps per run
#   NUM_ENVS        [4096]
#   PARALLEL        [2]          number of runs sharing the GPU at the same time
#   OUT_ROOT        [output/rsi_${MOTION}]
#   BACKUP_DIR      [""]         if set, OUT_ROOT is copied there every BACKUP_INTERVAL
#   BACKUP_INTERVAL [600]        seconds (e.g. BACKUP_DIR=/workspace/results/rsi_spinkick)
#   DRY_RUN         [0]          1 = only print the commands
# Example: SEEDS="0" MAX_SAMPLES=2000000 bash scripts/run_rsi_experiment.sh
# =============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

MOTION="${MOTION:-spinkick}"
SEEDS="${SEEDS:-0 1 2}"
CONDS="${CONDS:-norsi rsi}"
MAX_SAMPLES="${MAX_SAMPLES:-300000000}"
NUM_ENVS="${NUM_ENVS:-4096}"
PARALLEL="${PARALLEL:-2}"
OUT_ROOT="${OUT_ROOT:-output/rsi_${MOTION}}"
BACKUP_DIR="${BACKUP_DIR:-}"
BACKUP_INTERVAL="${BACKUP_INTERVAL:-600}"
DRY_RUN="${DRY_RUN:-0}"

log() { printf '\033[1;34m[%s]\033[0m %s\n' "$(date '+%F %T')" "$*"; }

for cond in $CONDS; do
    arg_file="args/deepmimic_humanoid_${MOTION}_${cond}_args.txt"
    [ -f "$arg_file" ] || { echo "Missing $arg_file (MOTION=$MOTION, cond=$cond)"; exit 1; }
done

if [ "$DRY_RUN" != "1" ]; then
    python -c "import isaacgym, torch; assert torch.cuda.is_available()" 2>/dev/null || {
        echo "Isaac Gym / CUDA not available. Activate the env first:"
        echo "  source ~/miniforge3/etc/profile.d/conda.sh && conda activate mimickit"
        exit 1
    }
    [ -f "data/motions/humanoid/humanoid_${MOTION}.pkl" ] || {
        echo "Motion data missing: run scripts/runpod/setup_runpod.sh first."; exit 1; }
fi

backup() {
    [ -n "$BACKUP_DIR" ] && [ -d "$OUT_ROOT" ] || return 0
    mkdir -p "$BACKUP_DIR"
    # cp -u: only newer files; no permission/time changes (network volumes may forbid them)
    cp -ru "$OUT_ROOT/." "$BACKUP_DIR/" 2>/dev/null || log "warning: backup to $BACKUP_DIR failed"
}

backup_pid=""
if [ -n "$BACKUP_DIR" ] && [ "$DRY_RUN" != "1" ]; then
    ( while true; do sleep "$BACKUP_INTERVAL"; backup; done ) &
    backup_pid=$!
fi
cleanup() {
    if [ -n "$backup_pid" ]; then kill "$backup_pid" 2>/dev/null || true; fi
    if [ "$DRY_RUN" != "1" ]; then backup; fi
}
trap cleanup EXIT

# Runs one (cond, seed) job; output goes to $out_dir/stdout.log.
run_one() {
    local cond=$1 seed=$2
    local out_dir="$OUT_ROOT/$cond/seed$seed"
    local cmd=(python mimickit/run.py
               --arg_file "args/deepmimic_humanoid_${MOTION}_${cond}_args.txt"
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
        return 0
    fi
    if [ -d "$out_dir" ]; then
        log "found unfinished run in $out_dir, restarting it from scratch"
        rm -rf "$out_dir"
    fi
    mkdir -p "$out_dir"
    {
        echo "motion:      $MOTION"
        echo "condition:   $cond"
        echo "seed:        $seed"
        echo "max_samples: $MAX_SAMPLES"
        echo "num_envs:    $NUM_ENVS"
        echo "parallel:    $PARALLEL"
        echo "git commit:  $(git rev-parse HEAD 2>/dev/null || echo unknown)$(git diff --quiet 2>/dev/null || echo ' (dirty)')"
        echo "gpu:         $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1)"
        echo "started:     $(date '+%F %T')"
        echo "command:     ${cmd[*]}"
    } > "$out_dir/run_info.txt"

    log "start $cond seed$seed -> $out_dir  (follow: tail -f $out_dir/stdout.log)"
    local start; start=$(date +%s)
    if "${cmd[@]}" > "$out_dir/stdout.log" 2>&1; then
        local mins=$(( ($(date +%s) - start) / 60 ))
        echo "finished:    $(date '+%F %T') (${mins} min)" >> "$out_dir/run_info.txt"
        touch "$out_dir/DONE"
        log "done  $cond seed$seed in ${mins} min"
    else
        log "FAILED $cond seed$seed, see $out_dir/stdout.log"
        return 1
    fi
}

# Build the job list, skipping finished runs.
jobs_list=()
for seed in $SEEDS; do
    for cond in $CONDS; do
        if [ -f "$OUT_ROOT/$cond/seed$seed/DONE" ]; then
            log "skip $cond seed$seed (already done)"
        else
            jobs_list+=("$cond:$seed")
        fi
    done
done

log "motion=$MOTION seeds=[$SEEDS] conds=[$CONDS] max_samples=$MAX_SAMPLES num_envs=$NUM_ENVS" \
    "parallel=$PARALLEL out=$OUT_ROOT backup=${BACKUP_DIR:-none} jobs=${#jobs_list[@]}"

failed=0
i=0
while [ $i -lt ${#jobs_list[@]} ]; do
    pids=()
    for (( k=0; k<PARALLEL && i<${#jobs_list[@]}; k++, i++ )); do
        job=${jobs_list[$i]}
        run_one "${job%%:*}" "${job##*:}" &
        pids+=($!)
        sleep 5   # stagger start-up (Isaac Gym init / torch.compile)
    done
    for pid in "${pids[@]}"; do
        wait "$pid" || failed=1
    done
    backup
    [ $failed -eq 0 ] || { log "a run failed, stopping"; exit 1; }
done

log "all runs finished."
echo "Copy results to your laptop, e.g.:"
echo "  scp -r -P <port> -i ~/.ssh/id_ed25519_runpod root@<ip>:$REPO_DIR/$OUT_ROOT ./output/"
echo "Then: python scripts/plot_rsi_results.py --root $OUT_ROOT --motion $MOTION"
