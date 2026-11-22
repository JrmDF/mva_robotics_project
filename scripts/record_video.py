"""Record an mp4 of a trained MimicKit policy (headless, Isaac Gym camera sensor).

The agent is put in TEST mode, so the rollout uses the evaluation settings of the
env config (for our RSI configs: start at t = 0, early termination disabled) and
deterministic actions. The reference character is shown next to the simulated one.

Run from the repo root on the GPU machine, e.g.:
    python scripts/record_video.py \
        --arg_file args/deepmimic_humanoid_spinkick_norsi_args.txt \
        --model_file output/rsi_spinkick/norsi/seed0/model.pt \
        --out videos/spinkick_norsi_seed0.mp4 --seconds 10
"""
import argparse
import os
import sys

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Headless Vulkan workaround written by scripts/runpod/setup_runpod.sh (the default
# GLX-based NVIDIA ICD fails without a display and Isaac Gym segfaults in create_sim).
_EGL_ICD = os.path.expanduser("~/vulkan/nvidia_egl_icd.json")
if "VK_ICD_FILENAMES" not in os.environ and os.path.isfile(_EGL_ICD):
    os.environ["VK_ICD_FILENAMES"] = _EGL_ICD
sys.path.insert(0, os.path.join(REPO_DIR, "mimickit"))

import run as mk_run  # noqa: E402  (imports Isaac Gym before torch)
import learning.base_agent as base_agent  # noqa: E402
import util.mp_util as mp_util  # noqa: E402

import numpy as np  # noqa: E402
import torch  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--arg_file", required=True)
    parser.add_argument("--model_file", required=True)
    parser.add_argument("--out", required=True, help="output .mp4 path")
    parser.add_argument("--seconds", type=float, default=10.0, help="length of the rollout")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--device", default="cuda:0")
    args = parser.parse_args()

    os.chdir(REPO_DIR)  # config files use paths relative to the repo root
    mk_args = mk_run.load_args(["record_video", "--arg_file", args.arg_file,
                                "--video", "true", "--rand_seed", str(args.seed)])

    mk_run.disable_torch_compile()
    mp_util.init(0, 1, args.device, int(np.random.randint(6000, 7000)))
    mk_run.set_rand_seed(mk_args)

    env = mk_run.build_env(mk_args, num_envs=1, device=args.device, visualize=False)
    agent = mk_run.build_agent(mk_args, env, args.device)
    agent.load(args.model_file)

    agent.eval()
    agent.set_mode(base_agent.AgentMode.TEST)  # also starts the video recording

    engine = env._engine
    dt = engine.get_timestep()
    num_steps = int(np.ceil(args.seconds / dt))

    total_reward = 0.0
    num_resets = 0
    with torch.no_grad():
        obs, info = agent._reset_envs()
        for _ in range(num_steps):
            action, _ = agent._decide_action(obs, info)
            obs, reward, done, info = agent._step_env(action)
            total_reward += reward[0].item()
            if done[0].item() != 0:
                num_resets += 1
            obs, info = agent._reset_done_envs(done)

    video = engine.get_video_recording()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    video.save(args.out)
    print(f"saved {args.out}: {video.get_num_frames()} frames at {video.get_fps()} fps, "
          f"{num_steps} steps, return {total_reward:.2f} "
          f"(normalized {total_reward / num_steps:.3f}), episode ends: {num_resets}")


if __name__ == "__main__":
    main()
