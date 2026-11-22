"""Failure-prioritized reference state initialization (RSI).

Uniform RSI starts each training episode at a motion time t ~ U(0, T). Here the
motion is split into `num_bins` phase bins and start bins that often lead to an
early failure are sampled more often:

    fail_k  = failure rate of episodes that started in bin k, where an episode
              "fails" if early termination is triggered within `fail_horizon`
              seconds after its start (estimated with exponentially decayed
              counts and a Beta(1, 1) prior, so every bin starts at 0.5)
    w_k     = (fail_k + eps) ** alpha / sum_j (fail_j + eps) ** alpha
    p_k     = (1 - lam) / num_bins + lam * w_k

The start time is then drawn uniformly inside the sampled bin. With lam = 0 this
is exactly uniform RSI (in distribution). Only the start distribution changes;
the evaluation protocol is untouched.

Only looking at failures within `fail_horizon` of the start attributes a fall to
the phase where the episode began rather than to wherever the character finally
hits the ground (falls usually happen some time after the actual mistake).

Statistics are kept per motion, so datasets with several clips are supported.
This module has no simulator dependency and is unit-tested in
tests/test_adaptive_rsi.py.
"""
import torch


class FailureRSISampler:
    def __init__(self, num_envs, motion_lengths, num_bins=16, lam=0.5, alpha=1.0, eps=0.05,
                 fail_horizon=0.5, stat_decay=0.995, device="cpu"):
        assert num_bins >= 1
        assert 0.0 <= lam <= 1.0
        assert alpha >= 0.0 and eps >= 0.0
        assert fail_horizon > 0.0
        assert 0.0 < stat_decay <= 1.0

        self._device = device
        self._motion_lengths = motion_lengths.to(device=device, dtype=torch.float)
        self._num_motions = self._motion_lengths.shape[0]
        self._num_bins = num_bins
        self._lam = lam
        self._alpha = alpha
        self._eps = eps
        self._fail_horizon = fail_horizon
        self._stat_decay = stat_decay

        stat_shape = [self._num_motions, num_bins]
        self._fail_counts = torch.zeros(stat_shape, device=device, dtype=torch.float)
        self._total_counts = torch.zeros(stat_shape, device=device, dtype=torch.float)

        # per-env bookkeeping of the episode currently running
        self._env_motion = torch.zeros(num_envs, device=device, dtype=torch.long)
        self._env_bin = torch.zeros(num_envs, device=device, dtype=torch.long)
        self._env_pending = torch.zeros(num_envs, device=device, dtype=torch.bool)
        return

    def get_num_bins(self):
        return self._num_bins

    def get_fail_rates(self):
        """Estimated failure rate per (motion, bin), Beta(1, 1) prior."""
        return (self._fail_counts + 1.0) / (self._total_counts + 2.0)

    def get_counts(self):
        return self._total_counts

    def get_probs(self):
        """Start-bin sampling distribution per motion, shape [num_motions, num_bins]."""
        w = torch.pow(self.get_fail_rates() + self._eps, self._alpha)
        w = w / torch.sum(w, dim=-1, keepdim=True)
        return (1.0 - self._lam) / self._num_bins + self._lam * w

    def sample_times(self, motion_ids):
        """Samples start times (seconds) for the given motions."""
        n = motion_ids.shape[0]
        probs = self.get_probs()[motion_ids]
        bins = torch.multinomial(probs, num_samples=1, replacement=True).squeeze(-1)
        u = torch.rand(n, device=self._device)
        phase = (bins.float() + u) / self._num_bins
        return phase * self._motion_lengths[motion_ids]

    def time_to_bin(self, motion_ids, motion_times):
        phase = motion_times / self._motion_lengths[motion_ids]
        bins = torch.floor(phase * self._num_bins).long()
        return torch.clamp(bins, 0, self._num_bins - 1)

    def start_episodes(self, env_ids, motion_ids, motion_times):
        """Registers newly reset episodes (call after their start time is known)."""
        self._env_motion[env_ids] = motion_ids
        self._env_bin[env_ids] = self.time_to_bin(motion_ids, motion_times)
        self._env_pending[env_ids] = True
        return

    def cancel_pending(self, env_ids=None):
        """Stops tracking running episodes (e.g. episodes started in test mode)."""
        if env_ids is None:
            self._env_pending[:] = False
        else:
            self._env_pending[env_ids] = False
        return

    def update(self, time_buf, done_buf, fail_flag, null_flag):
        """Call once per env step, after the done flags have been computed.

        time_buf: time since the start of each env's episode (s)
        done_buf: done flag per env; `fail_flag` marks early termination and
                  `null_flag` a running episode
        """
        pending = self._env_pending
        failed = pending & (done_buf == fail_flag) & (time_buf <= self._fail_horizon + 1e-6)
        # survived the horizon, or ended for another reason (timeout / motion end)
        resolved = pending & (failed | (time_buf >= self._fail_horizon) | (done_buf != null_flag))

        if self._stat_decay < 1.0:
            self._fail_counts.mul_(self._stat_decay)
            self._total_counts.mul_(self._stat_decay)

        flat_idx = self._env_motion * self._num_bins + self._env_bin
        ones = torch.ones_like(flat_idx, dtype=torch.float)
        self._total_counts.view(-1).index_add_(0, flat_idx, ones * resolved.float())
        self._fail_counts.view(-1).index_add_(0, flat_idx, ones * failed.float())

        self._env_pending &= ~resolved
        return
