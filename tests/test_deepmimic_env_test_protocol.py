"""Tests the TEST-mode reset/termination options of DeepMimicEnv without a simulator
(motion library stubbed). Needs pyyaml + gymnasium + torch.

Covers:
  - no test_* keys  -> original behaviour (RC also used and advanced in TEST mode)
  - test_rand_reset False -> TEST episodes start at t = 0, RC only used/advanced in TRAIN mode
  - test_rand_reset True  -> TEST episodes start at a uniform random time
  - test_enable_early_termination -> ET flag chosen by mode

Run from the repo root:  python tests/test_deepmimic_env_test_protocol.py
"""
import os
import sys

import torch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mimickit"))
import envs.base_env as base_env  # noqa: E402
import envs.deepmimic_env as deepmimic_env  # noqa: E402

TRAIN, TEST = base_env.EnvMode.TRAIN, base_env.EnvMode.TEST
MOTION_LEN = 2.0


class StubMotionLib:
    def sample_motions(self, n):
        return torch.zeros(n, dtype=torch.long)

    def sample_time(self, motion_ids):
        return 0.5 + torch.rand(motion_ids.shape[0]) * (MOTION_LEN - 0.5)  # never exactly 0

    def get_time_at_phase(self, motion_ids, phase):
        return phase * MOTION_LEN * torch.ones(motion_ids.shape[0])


def make_env(rand_reset=True, rc=False, test_rand_reset=None, et=True, test_et=None, num_envs=4):
    env = deepmimic_env.DeepMimicEnv.__new__(deepmimic_env.DeepMimicEnv)
    env._mode = TRAIN
    env._device = "cpu"
    env._motion_lib = StubMotionLib()
    env._rand_reset = rand_reset
    env._test_rand_reset = test_rand_reset
    env._enable_early_termination = et
    env._test_enable_early_termination = et if test_et is None else test_et
    env._rc_enable = rc
    env._rc_num_intervals = 10
    env._rc_eps_per_stage = 2 * num_envs
    env._rc_stage = 9
    env._rc_n_started = 0
    env._rc_phase = torch.zeros(())
    env._set_rc_stage(9)
    env._motion_times_seen = []
    # the simulator-dependent parts of a reset are stubbed out
    env._reset_ref_motion = lambda env_ids: env._motion_times_seen.append(env._sample_motion_times(len(env_ids))[1])
    env._ref_state_init = lambda env_ids: None
    env._enable_ref_char = lambda: False
    return env


def reset(env, mode, n=4):
    env._mode = mode
    env._reset_char(torch.arange(n))
    return env._motion_times_seen[-1]


def test_original_behaviour_without_keys():
    env = make_env(rc=True)                                   # no test_* keys
    t = reset(env, TEST)
    assert torch.allclose(t, torch.full_like(t, 0.9 * MOTION_LEN)), "RC phase used in TEST (original)"
    for _ in range(3):
        reset(env, TEST)
    assert env._rc_stage < 9, "RC advanced by TEST resets (original behaviour)"

    env = make_env(rand_reset=True)
    assert torch.all(reset(env, TEST) > 0), "random start in TEST (original)"


def test_rc_with_test_t0():
    env = make_env(rc=True, test_rand_reset=False)
    t = reset(env, TRAIN)
    assert torch.allclose(t, torch.full_like(t, 0.9 * MOTION_LEN)), "RC phase in TRAIN"
    for _ in range(5):
        t = reset(env, TEST)
        assert torch.all(t == 0), "TEST starts at t = 0"
    assert env._rc_stage == 9 and env._rc_n_started == 4, "TEST resets must not advance RC"
    for _ in range(3):
        reset(env, TRAIN)
    assert env._rc_stage == 8, "TRAIN resets still advance RC"


def test_rsi_with_test_t0_and_random():
    env = make_env(rand_reset=True, test_rand_reset=False)
    assert torch.all(reset(env, TRAIN) > 0), "RSI in TRAIN"
    assert torch.all(reset(env, TEST) == 0), "t = 0 in TEST"

    env = make_env(rand_reset=False, test_rand_reset=True)
    assert torch.all(reset(env, TRAIN) == 0), "no RSI in TRAIN"
    assert torch.all(reset(env, TEST) > 0), "random start in TEST"


def test_early_termination_flag_by_mode():
    # _update_done needs the simulator; check the flag it passes to compute_done instead
    captured = {}
    orig = deepmimic_env.compute_done
    deepmimic_env.compute_done = lambda **kw: captured.update(kw) or kw["done_buf"]
    try:
        env = make_env(et=True, test_et=False)
        env._done_buf = torch.zeros(4, dtype=torch.long)
        env._time_buf = torch.zeros(4)
        env._episode_length = 10.0
        env._motion_ids = torch.zeros(4, dtype=torch.long)
        env._ref_root_rot = env._ref_body_pos = env._contact_body_ids = None
        env._pose_termination, env._pose_termination_dist, env._global_obs = True, 1.0, True
        env._enable_tar_obs = True
        env._get_motion_times = lambda: torch.zeros(4)
        env._get_char_id = lambda: 0

        class L:
            def get_motion_length(self, ids): return torch.full((4,), MOTION_LEN)
            def get_motion_loop_mode(self, ids): return torch.zeros(4, dtype=torch.long)

        class E:
            def get_root_rot(self, i): return None
            def get_body_pos(self, i): return None
            def get_ground_contact_forces(self, i): return None

        env._motion_lib, env._engine = L(), E()
        for mode, expected in [(TRAIN, True), (TEST, False)]:
            env._mode = mode
            env._update_done()
            assert captured["enable_early_termination"] is expected, (mode, captured["enable_early_termination"])
    finally:
        deepmimic_env.compute_done = orig


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok ", name)
    print("all tests passed")
