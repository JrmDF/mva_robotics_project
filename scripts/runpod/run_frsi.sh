#!/usr/bin/env bash
# =============================================================================
# One-shot runner for the failure-prioritized RSI (frsi) experiment on a fresh or
# restarted RunPod pod:
#   1. environment setup (idempotent, ~10 min after a restart; archives on /workspace)
#   2. short frsi check run (3M samples): must finish, log the Rsi_* columns, and the
#      failure statistics must have moved away from their 0.5 prior
#   3. full run: CONDS x SEEDS, PARALLEL at a time, backed up to the network volume
#
# Usage (inside tmux, from the repo on the local disk):
#   spinkick (only frsi; norsi/rsi were run before):
#     bash scripts/runpod/run_frsi.sh 2>&1 | tee ~/frsi.log
#   sideflip (all three conditions):
#     MOTION=sideflip CONDS="norsi rsi frsi" bash scripts/runpod/run_frsi.sh 2>&1 | tee ~/sideflip.log
#
# Options (environment variables, defaults in brackets):
#   MOTION      [spinkick]   uses args/deepmimic_humanoid_${MOTION}_${cond}_args.txt
#   CONDS       [frsi]       conditions of the full run
#   SEEDS       ["0 1 2"]
#   MAX_SAMPLES [300000000]
#   PARALLEL    [2]          runs sharing the GPU
#   OUT_ROOT    [output/rsi_${MOTION}]
#   BACKUP_DIR  [/workspace/results/rsi_${MOTION}]
#   SKIP_CHECK  [0]          1 = skip step 2
# =============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_DIR"
MOTION="${MOTION:-spinkick}"
CONDS="${CONDS:-frsi}"
SEEDS="${SEEDS:-0 1 2}"
MAX_SAMPLES="${MAX_SAMPLES:-300000000}"
PARALLEL="${PARALLEL:-2}"
OUT_ROOT="${OUT_ROOT:-output/rsi_${MOTION}}"
BACKUP_DIR="${BACKUP_DIR:-/workspace/results/rsi_${MOTION}}"

log() { printf '\n\033[1;32m[run_frsi]\033[0m %s\n' "$*"; }

for cond in $CONDS frsi; do
    [ -f "args/deepmimic_humanoid_${MOTION}_${cond}_args.txt" ] || {
        echo "Missing args/deepmimic_humanoid_${MOTION}_${cond}_args.txt"; exit 1; }
done

log "1/3 environment setup"
bash scripts/runpod/setup_runpod.sh

set +u
# shellcheck disable=SC1091
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate mimickit
set -u

motion_pkl="data/motions/humanoid/humanoid_${MOTION}.pkl"
[ -f "$motion_pkl" ] || {
    echo "Motion file $motion_pkl not found. Available humanoid motions:"
    ls data/motions/humanoid/; exit 1; }
python - "$motion_pkl" <<'EOF' || true
import pickle, sys
m = pickle.load(open(sys.argv[1], "rb"))
fps = m.get("fps") if isinstance(m, dict) else None
frames = m.get("frames") if isinstance(m, dict) else None
if fps and frames is not None:
    print(f"motion {sys.argv[1]}: {len(frames)} frames at {fps} fps -> {(len(frames) - 1) / fps:.3f} s, "
          f"loop_mode={m.get('loop_mode')}")
EOF

if [ "${SKIP_CHECK:-0}" != "1" ]; then
    log "2/3 short frsi check run on $MOTION (3M samples)"
    rm -rf "output/frsi_check_${MOTION}"
    MOTION="$MOTION" SEEDS="0" CONDS="frsi" MAX_SAMPLES=3000000 PARALLEL=1 \
        OUT_ROOT="output/frsi_check_${MOTION}" \
        bash scripts/run_rsi_experiment.sh
    python - "output/frsi_check_${MOTION}/frsi/seed0/log.txt" <<'EOF'
import re, sys
L = [l.split() for l in re.split(r"[\r\n]+", open(sys.argv[1]).read()) if l.strip()]
h, rows = L[0], [dict(zip(L[0], r)) for r in L[1:] if len(r) == len(L[0])]
assert "Rsi_Prob_00" in h, "Rsi_* columns missing: failure-prioritized RSI is not active"
last = rows[-1]
fail = [float(last[f"Rsi_Fail_{k:02d}"]) for k in range(16)]
prob = [float(last[f"Rsi_Prob_{k:02d}"]) for k in range(16)]
assert abs(sum(prob) - 1) < 1e-3, f"probabilities do not sum to 1: {sum(prob)}"
assert max(abs(f - 0.5) for f in fail) > 0.05, "failure statistics never updated (still at the prior)"
print("fail rates :", " ".join(f"{f:.2f}" for f in fail))
print("probs x 16 :", " ".join(f"{16 * p:.2f}" for p in prob))
print(f"samples/s  : {float(last['Samples_Per_Second']):.0f} "
      "(low at this stage because of torch.compile warm-up; ~48k once running)")
print(f"test return: {float(last['Test_Return']):.1f}")
print("CHECK OK")
EOF
fi

log "3/3 full run on $MOTION: conds [$CONDS], seeds [$SEEDS], $MAX_SAMPLES samples each," \
    "parallel $PARALLEL, backup to $BACKUP_DIR"
MOTION="$MOTION" SEEDS="$SEEDS" CONDS="$CONDS" MAX_SAMPLES="$MAX_SAMPLES" PARALLEL="$PARALLEL" \
    OUT_ROOT="$OUT_ROOT" BACKUP_DIR="$BACKUP_DIR" BACKUP_INTERVAL=600 \
    bash scripts/run_rsi_experiment.sh
log "done"
