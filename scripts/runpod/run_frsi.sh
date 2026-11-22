#!/usr/bin/env bash
# =============================================================================
# One-shot runner for the failure-prioritized RSI (frsi) experiment on a fresh or
# restarted RunPod pod:
#   1. environment setup (idempotent, ~10 min after a restart; archives on /workspace)
#   2. short frsi check run (3M samples): must finish, log the Rsi_* columns, and the
#      failure statistics must have moved away from their 0.5 prior
#   3. full run: 3 seeds x 300M samples, two at a time, backed up to the volume next
#      to the earlier norsi/rsi results
#
# Usage (inside tmux, from the repo on the local disk):
#   bash scripts/runpod/run_frsi.sh 2>&1 | tee ~/frsi.log
# Options: SKIP_CHECK=1 skips step 2; SEEDS / MAX_SAMPLES are passed through.
# =============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_DIR"
SEEDS="${SEEDS:-0 1 2}"
MAX_SAMPLES="${MAX_SAMPLES:-300000000}"
BACKUP_DIR="${BACKUP_DIR:-/workspace/results/rsi_spinkick}"

log() { printf '\n\033[1;32m[run_frsi]\033[0m %s\n' "$*"; }

log "1/3 environment setup"
bash scripts/runpod/setup_runpod.sh

set +u
# shellcheck disable=SC1091
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate mimickit
set -u

if [ "${SKIP_CHECK:-0}" != "1" ]; then
    log "2/3 short frsi check run (3M samples)"
    rm -rf output/frsi_check
    SEEDS="0" CONDS="frsi" MAX_SAMPLES=3000000 PARALLEL=1 OUT_ROOT=output/frsi_check \
        bash scripts/run_rsi_experiment.sh
    python - output/frsi_check/frsi/seed0/log.txt <<'EOF'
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
      "(uniform RSI alone: ~45-48k at this stage; much lower = investigate)")
print(f"test return: {float(last['Test_Return']):.1f}")
print("CHECK OK")
EOF
fi

log "3/3 full frsi run: seeds [$SEEDS], $MAX_SAMPLES samples each, backup to $BACKUP_DIR"
SEEDS="$SEEDS" CONDS="frsi" MAX_SAMPLES="$MAX_SAMPLES" PARALLEL=2 \
    OUT_ROOT=output/rsi_spinkick BACKUP_DIR="$BACKUP_DIR" BACKUP_INTERVAL=600 \
    bash scripts/run_rsi_experiment.sh
log "done"
