"""Tests the failure-prioritized RSI glue code in DeepMimicEnv without a simulator
(the engine and motion library are stubbed). Needs pyyaml + gymnasium + torch.

Run from the repo root:  python tests/test_deepmimic_env_rsi.py
"""
import os
import sys

import torch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mimickit"))
import envs.base_env as base_env  # noqa: E402
import envs.deepmimic_env as deepmimic_env  # noqa: E402
import envs.sim_env as sim_env  # noqa: E402
from envs.adaptive_rsi import FailureRSISampler  # noqa: E402

TRAIN, TEST = base_env.EnvMode.TRAIN, base_env.EnvMode.TEST
FAIL, NULL = base_env.DoneFlags.FAIL.value, base_env.DoneFlags.NULL.value
MOTION_LEN = 1.28


class StubEngine:
    def enabled_record_video(self):
        return False


class StubMotionLib:
    def sample_motions(self, n):
        return torch.zeros(n, dtype=torch.long)

    def sample_time(self, motion_ids):
        return torch.rand(motion_ids.shape[0]) * MOTION_LEN

    def get_motion_lengths(self):
        return torch.tensor([MOTION_LEN])


def make_env(num_envs=8, rsi_mode="failure", lam=1.0):
    env = deepmimic_env.DeepMimicEnv.__new__(deepmimic_env.DeepMimicEnv)
    env._mode = TRAIN
    env._device = "cpu"
    env._engine = StubEngine()
    env._diagnostics = dict()
    env._log_tracking_error = False
    env._rand_reset = True
    env._test_rand_reset = False
    env._motion_lib = StubMotionLib()
    env._time_buf = torch.zeros(num_envs)
    env._done_buf = torch.zeros(num_envs, dtype=torch.int)
    env._motion_ids = torch.zeros(num_envs, dtype=torch.long)
    env._motion_time_offsets = torch.zeros(num_envs)
    env._rsi_sampler = None
    if rsi_mode == "failure":
        env._rsi_sampler = FailureRSISampler(num_envs=num_envs, motion_lengths=torch.tensor([MOTION_LEN]),
                                             num_bins=4, lam=lam, alpha=1.0, eps=0.0,
                                             fail_horizon=0.5, stat_decay=1.0)
    # the parts of a reset that need the simulator are stubbed out
    def fake_reset_ref_motion(env_ids):
        ids, times = env._sample_motion_times(len(env_ids))
        env._motion_ids[env_ids] = ids
        env._motion_time_offsets[env_ids] = times
    env._reset_ref_motion = fake_reset_ref_motion
    env._ref_state_init = lambda env_ids: None
    env._enable_ref_char = lambda: False
    return env


def make_bin0_hard(sampler):
    sampler._fail_counts[0] = torch.tensor([100.0, 0.0, 0.0, 0.0])
    sampler._total_counts[0] = torch.tensor([100.0, 100.0, 100.0, 100.0])


def test_sampling_uses_sampler_only_in_train():
    torch.manual_seed(0)
    env = make_env()
    make_bin0_hard(env._rsi_sampler)
    _, t = env._sample_motion_times(20_000)
    frac_bin0 = (t < MOTION_LEN / 4).float().mean().item()
    assert frac_bin0 > 0.9, frac_bin0  # lam = 1 and bin 0 is by far the hardest

    env._mode = TEST  # test_rand_reset = False -> always t = 0
    _, t = env._sample_motion_times(100)
    assert torch.all(t == 0)


def test_uniform_mode_unchanged():
    torch.manual_seed(0)
    env = make_env(rsi_mode="uniform")
    _, t = env._sample_motion_times(40_000)
    frac_bin0 = (t < MOTION_LEN / 4).float().mean().item()
    assert abs(frac_bin0 - 0.25) < 0.01


def test_reset_registers_episode_and_step_updates():
    torch.manual_seed(0)
    env = make_env(num_envs=4, lam=0.0)
    env._reset_char(torch.arange(4))
    s = env._rsi_sampler
    assert torch.all(s._env_pending)
    assert torch.equal(s._env_bin, s.time_to_bin(env._motion_ids, env._motion_time_offsets))

    # one env falls at t = 0.2 s, the others survive past the horizon
    orig_step = sim_env.SimEnv.step
    def fake_step(self, action):
        self._time_buf += 0.1
        if abs(self._time_buf[0].item() - 0.2) < 1e-6:
            self._done_buf[0] = FAIL
        return None, None, self._done_buf, None
    sim_env.SimEnv.step = fake_step
    try:
        for _ in range(6):
            env.step(None)
    finally:
        sim_env.SimEnv.step = orig_step

    assert s._total_counts.sum().item() == 4
    assert s._fail_counts.sum().item() == 1
    assert s._fail_counts[0, s._env_bin[0]].item() == 1
    assert not torch.any(s._env_pending)


def test_test_mode_is_not_counted():
    env = make_env(num_envs=2)
    env._reset_char(torch.arange(2))           # train episodes are pending
    env.set_mode(TEST)                          # switch -> pending cancelled
    assert not torch.any(env._rsi_sampler._env_pending)
    env._reset_char(torch.arange(2))           # test resets are not registered
    assert not torch.any(env._rsi_sampler._env_pending)
    env._done_buf[:] = FAIL
    env._time_buf[:] = 0.1
    env._rsi_sampler.update(env._time_buf, env._done_buf, FAIL, NULL)
    assert env._rsi_sampler._total_counts.sum().item() == 0

    env.set_mode(TRAIN)
    env.set_mode(TRAIN)                         # same mode again: nothing cancelled
    env._reset_char(torch.arange(2))
    env.set_mode(TRAIN)
    assert torch.all(env._rsi_sampler._env_pending)


def test_diagnostics_columns():
    env = make_env()
    make_bin0_hard(env._rsi_sampler)
    diag = env.record_diagnostics()
    keys = sorted(k for k in diag if k.startswith("rsi_"))
    assert keys == sorted([f"rsi_fail_{k:02d}" for k in range(4)] + [f"rsi_prob_{k:02d}" for k in range(4)])
    probs = torch.tensor([float(diag[f"rsi_prob_{k:02d}"]) for k in range(4)])
    assert torch.isclose(probs.sum(), torch.tensor(1.0)) and probs[0] > 0.9


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)} tests passed")
