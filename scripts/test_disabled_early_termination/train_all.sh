#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

MAX_SAMPLES=${1:-300000000}

bash "${SCRIPT_DIR}/train_backflip.sh" "$MAX_SAMPLES"
bash "${SCRIPT_DIR}/train_spinkick.sh" "$MAX_SAMPLES"
bash "${SCRIPT_DIR}/train_sideflip.sh" "$MAX_SAMPLES"