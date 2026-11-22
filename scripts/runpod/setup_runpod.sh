#!/usr/bin/env bash
# =============================================================================
# MimicKit + Isaac Gym environment setup for a RunPod GPU pod.
#
# Safe to re-run: every step is skipped if already done.
#
# Storage layout (tested on RunPod, Ubuntu 24.04, RTX 4090):
#   - Local container disk ($HOME): this repo, the conda env, extracted Isaac Gym,
#     training outputs. Fast, but wiped when the pod is stopped/restarted.
#   - Persistent volume (/workspace): only plain archives (Isaac Gym package,
#     MimicKit_Data.zip, a git bundle of this repo) and result backups.
#     RunPod network volumes (fuse.geesefs) are slow for many small files and
#     forbid chmod/utime, which breaks git, conda and shutil.copy, so do not put
#     the repo or the env there. After a restart, re-clone and re-run this script
#     (~10 min, no re-upload/re-download needed).
#
# Prerequisites:
#   1. Pod with an NVIDIA GPU (e.g. RTX 4090; not Blackwell/RTX 50xx, unsupported
#      by torch 2.4.1) and a volume mounted at /workspace.
#   2. Download "IsaacGym_Preview_4_Package.tar.gz" (or .tar) from
#      https://developer.nvidia.com/isaac-gym (free NVIDIA account) and upload it
#      to /workspace/ (scp needs the "SSH over exposed TCP" address).
#   3. Get this repo onto the local disk, e.g. (private repo, no token on the pod):
#        on the laptop: git bundle create mva.bundle jiahua/mimickit
#                       scp -P <port> mva.bundle root@<ip>:/workspace/
#        on the pod:    git clone -b jiahua/mimickit /workspace/mva.bundle ~/mva_robotics_project
#
# Usage:
#   bash scripts/runpod/setup_runpod.sh                 # setup + checks
#   RUN_SMOKE_TEST=1 bash scripts/runpod/setup_runpod.sh # + short training run
#
# Afterwards, in every new shell:
#   source ~/miniforge3/etc/profile.d/conda.sh && conda activate mimickit
# =============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WORKSPACE="${WORKSPACE:-/workspace}"
CONDA_DIR="${CONDA_DIR:-$HOME/miniforge3}"
ENV_NAME="${ENV_NAME:-mimickit}"
# Browsers (e.g. Safari) often save the archive decompressed as .tar; accept both.
if [ -z "${ISAACGYM_TAR:-}" ]; then
    for cand in "$WORKSPACE/IsaacGym_Preview_4_Package.tar.gz" "$WORKSPACE/IsaacGym_Preview_4_Package.tar"; do
        if [ -f "$cand" ]; then ISAACGYM_TAR="$cand"; break; fi
    done
    ISAACGYM_TAR="${ISAACGYM_TAR:-$WORKSPACE/IsaacGym_Preview_4_Package.tar.gz}"
fi
ISAACGYM_DIR="${ISAACGYM_DIR:-$HOME/isaacgym}"
DATA_ZIP="${DATA_ZIP:-$WORKSPACE/MimicKit_Data.zip}"
# Official MimicKit assets/motions/models archive (link from the MimicKit README).
DATA_URL="https://1sfu-my.sharepoint.com/:u:/g/personal/xbpeng_sfu_ca/EclKq9pwdOBAl-17SogfMW0Bved4sodZBQ_5eZCiz9O--w?e=bqXBaa&download=1"
# Isaac Gym only supports Python <= 3.8; torch 2.4.1 is the last release for 3.8.
PYTHON_VERSION=3.8
TORCH_VERSION=2.4.1
TORCH_INDEX=https://download.pytorch.org/whl/cu121
# Isaac Gym uses the removed alias `np.float`, so numpy must stay < 1.24.
NUMPY_VERSION=1.23.5

log()  { printf '\n\033[1;34m[setup]\033[0m %s\n' "$*"; }
fail() { printf '\n\033[1;31m[setup] ERROR:\033[0m %s\n' "$*" >&2; exit 1; }

SUDO=""
if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; fi

# -----------------------------------------------------------------------------
log "0/7 Checking GPU"
command -v nvidia-smi >/dev/null || fail "nvidia-smi not found: this pod has no NVIDIA GPU/driver."
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader

# -----------------------------------------------------------------------------
log "1/7 System packages"
$SUDO apt-get update -qq
$SUDO apt-get install -y -qq --no-install-recommends \
    wget curl unzip tmux git rsync ca-certificates >/dev/null

# -----------------------------------------------------------------------------
log "2/7 Miniforge (conda) in $CONDA_DIR"
if [ ! -x "$CONDA_DIR/bin/conda" ]; then
    installer="$(mktemp -d)/miniforge.sh"
    wget -q -O "$installer" \
        "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh"
    bash "$installer" -b -p "$CONDA_DIR"
    rm -f "$installer"
else
    echo "already installed"
fi

# conda's activate scripts reference unset variables, so relax `set -u` here.
set +u
# shellcheck disable=SC1091
source "$CONDA_DIR/etc/profile.d/conda.sh"
if [ ! -d "$CONDA_DIR/envs/$ENV_NAME" ]; then
    conda create -y -q -n "$ENV_NAME" "python=$PYTHON_VERSION"
fi
conda activate "$ENV_NAME"
set -u

# Isaac Gym needs libpython3.8.so from the env at import time.
hook_dir="$CONDA_PREFIX/etc/conda/activate.d"
mkdir -p "$hook_dir"
cat > "$hook_dir/isaacgym_ld_path.sh" <<'EOF'
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"
EOF
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"

# Video recording needs Vulkan. In RunPod containers the default NVIDIA Vulkan ICD
# (libGLX_nvidia.so.0) fails without an X display ("Found no drivers"), which makes
# Isaac Gym segfault in create_sim. Registering the driver through libEGL_nvidia
# works headless. Only used when a graphics device is requested (--video true).
mkdir -p "$HOME/vulkan"
cat > "$HOME/vulkan/nvidia_egl_icd.json" <<'EOF2'
{
    "file_format_version" : "1.0.1",
    "ICD": { "library_path": "libEGL_nvidia.so.0", "api_version" : "1.3.0" }
}
EOF2
echo 'export VK_ICD_FILENAMES="$HOME/vulkan/nvidia_egl_icd.json"' > "$hook_dir/vulkan_egl_icd.sh"
export VK_ICD_FILENAMES="$HOME/vulkan/nvidia_egl_icd.json"
echo "python: $(python --version) at $(command -v python)"

# -----------------------------------------------------------------------------
log "3/7 PyTorch $TORCH_VERSION (CUDA 12.1 wheels)"
if python -c "import torch, sys; sys.exit(0 if torch.__version__.startswith('$TORCH_VERSION') else 1)" 2>/dev/null; then
    echo "already installed"
else
    pip install -q "torch==$TORCH_VERSION" --index-url "$TORCH_INDEX"
fi

# -----------------------------------------------------------------------------
log "4/7 Isaac Gym"
if [ ! -d "$ISAACGYM_DIR/python" ]; then
    [ -f "$ISAACGYM_TAR" ] || fail "Isaac Gym archive not found at $ISAACGYM_TAR.
    Download IsaacGym_Preview_4_Package.tar(.gz) from https://developer.nvidia.com/isaac-gym
    and upload it there (or set ISAACGYM_TAR=/path/to/archive)."
    # GNU tar auto-detects gzip, so this works for both .tar and .tar.gz
    tar -xf "$ISAACGYM_TAR" -C "$(dirname "$ISAACGYM_DIR")"
    [ -d "$ISAACGYM_DIR/python" ] || fail "Unexpected archive layout: $ISAACGYM_DIR/python missing."
fi
if python -c "import isaacgym" 2>/dev/null; then
    echo "already installed"
else
    pip install -q -e "$ISAACGYM_DIR/python"
fi

# -----------------------------------------------------------------------------
log "5/7 MimicKit Python dependencies"
# Same as requirements.txt minus `diffusers` (only used by the SMP method, and
# its recent versions do not support Python 3.8). numpy is pinned in the same
# command so the resolver cannot upgrade it. moviepy<2 for Python 3.8.
pip install -q \
    "numpy==$NUMPY_VERSION" \
    gymnasium "moviepy<2" matplotlib pillow pyyaml pyglet \
    tensorboardX tensorboard wandb

# -----------------------------------------------------------------------------
log "6/7 MimicKit data (assets, motions, models, logs)"
if [ -f "$REPO_DIR/data/motions/humanoid/humanoid_backflip.pkl" ] \
   && [ -f "$REPO_DIR/data/assets/humanoid/humanoid.xml" ]; then
    echo "already present"
else
    if [ ! -f "$DATA_ZIP" ]; then
        echo "downloading (~400 MB) ..."
        cookie_jar="$(mktemp)"
        # SharePoint sets a session cookie on redirect; without it the download returns 401.
        curl -fL --retry 3 -c "$cookie_jar" -b "$cookie_jar" -o "$DATA_ZIP.part" "$DATA_URL" \
            || fail "Download failed. Download MimicKit_Data.zip manually from the link in
    README.md and upload it to $DATA_ZIP (or set DATA_ZIP=...)."
        rm -f "$cookie_jar"
        mv "$DATA_ZIP.part" "$DATA_ZIP"
    fi
    unzip -tq "$DATA_ZIP" >/dev/null || fail "$DATA_ZIP is corrupt; delete it and re-run."
    extract_dir="$(mktemp -d)"
    unzip -q "$DATA_ZIP" -d "$extract_dir"
    src="$extract_dir/MimicKit_Data"
    [ -d "$src/motions" ] || fail "Unexpected zip layout (no MimicKit_Data/motions)."
    for sub in assets motions models logs; do
        mkdir -p "$REPO_DIR/data/$sub"
        cp -rn "$src/$sub/." "$REPO_DIR/data/$sub/"   # -n: never overwrite repo files
    done
    rm -rf "$extract_dir"
fi
ls "$REPO_DIR/data/motions/humanoid/humanoid_backflip.pkl"

# -----------------------------------------------------------------------------
log "7/7 Sanity checks"
cd "$REPO_DIR"
python - <<'EOF'
import isaacgym                      # must be imported before torch
from isaacgym import gymapi
import numpy as np
import torch

assert torch.cuda.is_available(), "torch cannot see the GPU"
print(f"torch {torch.__version__} | CUDA {torch.version.cuda} | {torch.cuda.get_device_name(0)}")
print(f"numpy {np.__version__}")

gym = gymapi.acquire_gym()
params = gymapi.SimParams()
params.up_axis = gymapi.UP_AXIS_Z
params.use_gpu_pipeline = True
params.physx.use_gpu = True
sim = gym.create_sim(0, -1, gymapi.SIM_PHYSX, params)   # -1 = headless
assert sim is not None, "Isaac Gym failed to create a GPU PhysX sim"
gym.destroy_sim(sim)
print("Isaac Gym headless GPU sim: OK")
EOF

if [ "${RUN_SMOKE_TEST:-0}" = "1" ]; then
    log "Smoke test: short DeepMimic training run (default spinkick config)"
    python mimickit/run.py --arg_file args/deepmimic_humanoid_ppo_args.txt \
        --visualize false --num_envs 1024 --max_samples 500000 \
        --out_dir output/smoke_test
    echo "smoke test finished, outputs in output/smoke_test/"
fi

log "Done. In new shells run:"
echo "  source $CONDA_DIR/etc/profile.d/conda.sh && conda activate $ENV_NAME && cd $REPO_DIR"
