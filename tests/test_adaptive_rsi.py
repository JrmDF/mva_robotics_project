"""Unit tests for mimickit/envs/adaptive_rsi.py (no simulator needed).

Run from the repo root:  python tests/test_adaptive_rsi.py
"""
import os
import sys

import torch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mimickit"))
from envs.adaptive_rsi import FailureRSISampler  # noqa: E402

NULL, FAIL, SUCC, TIME = 0, 1, 2, 3


def bin_hist(sampler, motion_ids, times):
    bins = sampler.time_to_bin(motion_ids, times)
    return torch.bincount(bins, minlength=sampler.get_num_bins()).float() / bins.numel()


def test_lambda0_is_uniform():
    torch.manual_seed(0)
    s = FailureRSISampler(num_envs=4, motion_lengths=torch.tensor([1.28]), num_bins=16, lam=0.0)
    s._fail_counts[0, 3] = 50.0  # statistics must not matter with lam = 0
    s._total_counts[0, 3] = 60.0
    ids = torch.zeros(400_000, dtype=torch.long)
    t = s.sample_times(ids)
    assert torch.all(t >= 0) and torch.all(t < 1.28)
    h = bin_hist(s, ids, t)
    assert torch.allclose(h, torch.full_like(h, 1 / 16), atol=0.003), h
    # also uniform inside the motion, not only across bins
    fine = torch.histc(t, bins=64, min=0, max=1.28) / t.numel()
    assert torch.allclose(fine, torch.full_like(fine, 1 / 64), atol=0.002)


def test_prior_is_uniform():
    s = FailureRSISampler(num_envs=1, motion_lengths=torch.tensor([1.0]), num_bins=8, lam=0.7)
    assert torch.allclose(s.get_fail_rates(), torch.full((1, 8), 0.5))
    assert torch.allclose(s.get_probs(), torch.full((1, 8), 1 / 8))


def test_probs_formula():
    s = FailureRSISampler(num_envs=1, motion_lengths=torch.tensor([1.0]), num_bins=4,
                          lam=0.5, alpha=2.0, eps=0.1)
    s._fail_counts[0] = torch.tensor([0.0, 8.0, 3.0, 1.0])
    s._total_counts[0] = torch.tensor([8.0, 8.0, 8.0, 8.0])
    rates = (s._fail_counts[0] + 1) / (s._total_counts[0] + 2)
    w = (rates + 0.1) ** 2
    expected = 0.5 / 4 + 0.5 * w / w.sum()
    assert torch.allclose(s.get_probs()[0], expected)
    assert torch.isclose(s.get_probs().sum(), torch.tensor(1.0))


def test_update_attribution():
    """Failure only counts within the horizon; timeouts and late falls count as success."""
    s = FailureRSISampler(num_envs=5, motion_lengths=torch.tensor([1.0]), num_bins=4,
                          fail_horizon=0.5, stat_decay=1.0)
    env_ids = torch.arange(5)
    motion_ids = torch.zeros(5, dtype=torch.long)
    start = torch.tensor([0.1, 0.3, 0.6, 0.9, 0.1])  # bins 0, 1, 2, 3, 0
    s.start_episodes(env_ids, motion_ids, start)
    s.cancel_pending(torch.tensor([4]))  # e.g. started in test mode: never counted

    fail_t = {0: 0.3, 1: 0.8}   # env0 falls early, env1 falls after the horizon
    time_t = {2: 0.2}           # env2 ends early by timeout
    done = torch.zeros(5, dtype=torch.int)
    for step in range(1, 11):
        t = step * 0.1
        for e, ft in fail_t.items():
            if abs(t - ft) < 1e-6:
                done[e] = FAIL
        for e, tt in time_t.items():
            if abs(t - tt) < 1e-6:
                done[e] = TIME
        s.update(torch.full((5,), t), done, FAIL, NULL)
        done[done != NULL] = NULL  # env is reset; not restarted here

    assert s._total_counts[0].tolist() == [1.0, 1.0, 1.0, 1.0], s._total_counts
    assert s._fail_counts[0].tolist() == [1.0, 0.0, 0.0, 0.0], s._fail_counts
    assert not torch.any(s._env_pending)


def test_decay():
    s = FailureRSISampler(num_envs=1, motion_lengths=torch.tensor([1.0]), num_bins=2,
                          stat_decay=0.5)
    s._fail_counts[0, 0] = 4.0
    s._total_counts[0, 0] = 8.0
    s.update(torch.zeros(1), torch.zeros(1, dtype=torch.int), FAIL, NULL)
    assert s._fail_counts[0, 0].item() == 2.0 and s._total_counts[0, 0].item() == 4.0


def test_converges_to_hard_bins():
    """Synthetic task: bins 6-9 fail with prob 0.9, the others with 0.1."""
    torch.manual_seed(1)
    num_envs, K, lam = 4096, 16, 0.5
    s = FailureRSISampler(num_envs=num_envs, motion_lengths=torch.tensor([1.28]), num_bins=K,
                          lam=lam, alpha=1.0, eps=0.05, fail_horizon=0.5, stat_decay=0.99)
    true_fail = torch.full((K,), 0.1)
    true_fail[6:10] = 0.9
    env_ids = torch.arange(num_envs)
    motion_ids = torch.zeros(num_envs, dtype=torch.long)
    last_bins = None
    for _ in range(300):
        t0 = s.sample_times(motion_ids)
        s.start_episodes(env_ids, motion_ids, t0)
        bins = s.time_to_bin(motion_ids, t0)
        fails = torch.rand(num_envs) < true_fail[bins]
        done = torch.where(fails, FAIL, NULL).int()
        s.update(torch.full((num_envs,), 0.1), done, FAIL, NULL)                     # early falls
        s.update(torch.full((num_envs,), 0.5), torch.zeros(num_envs, dtype=torch.int), FAIL, NULL)  # survivors
        last_bins = bins

    rates = s.get_fail_rates()[0]
    assert torch.allclose(rates, true_fail, atol=0.05), rates
    w = (true_fail + 0.05) / (true_fail + 0.05).sum()
    expected = (1 - lam) / K + lam * w
    probs = s.get_probs()[0]
    assert torch.allclose(probs, expected, atol=0.01), (probs, expected)
    # hard bins: 1/32 + 0.5 * 0.95/5.6 = 0.116, easy bins: 1/32 + 0.5 * 0.15/5.6 = 0.045 (~2.6x);
    # easy bins keep at least the uniform floor (1 - lam) / K
    assert probs[6:10].min() > 2.4 * probs[:6].max()
    assert probs.min() >= (1 - lam) / K
    freq = torch.bincount(last_bins, minlength=K).float() / num_envs
    assert torch.allclose(freq, probs, atol=0.02)


def test_multiple_motions():
    torch.manual_seed(2)
    s = FailureRSISampler(num_envs=2, motion_lengths=torch.tensor([1.0, 2.0]), num_bins=4,
                          lam=1.0, stat_decay=1.0)
    s.start_episodes(torch.tensor([0, 1]), torch.tensor([0, 1]), torch.tensor([0.1, 1.9]))
    s.update(torch.tensor([0.1, 0.1]), torch.tensor([FAIL, NULL], dtype=torch.int), FAIL, NULL)
    s.update(torch.tensor([0.6, 0.6]), torch.tensor([NULL, NULL], dtype=torch.int), FAIL, NULL)
    assert s._fail_counts.tolist() == [[1, 0, 0, 0], [0, 0, 0, 0]]
    assert s._total_counts.tolist() == [[1, 0, 0, 0], [0, 0, 0, 1]]
    t = s.sample_times(torch.ones(10_000, dtype=torch.long))
    assert torch.all(t >= 0) and torch.all(t < 2.0)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)} tests passed")
