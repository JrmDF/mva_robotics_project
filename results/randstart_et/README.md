# Evaluation with random start + early termination (jeremy/mimickit test protocol)

All runs: MimicKit + Isaac Gym, RTX 4090, 4096 envs, 300M samples, seeds 0-2.
Normalized return = Test_Return / 300 (10 s episodes at 30 Hz).

## Protocols
- **A (this folder):** test episodes start at t ~ U(0, T), early termination ON. This is the
  stock MimicKit / jeremy/mimickit behaviour (`test_rand_reset: True`, `test_enable_early_termination: True`).
- **B (our original runs, `figures/rsi_*.pdf`):** test episodes start at t = 0, early termination OFF.
  This is the DeepMimic paper ablation protocol (Sec. 10.4).

Training is identical under A and B; only the periodic test episodes differ.

## Contents
- `eval/*_randstart_et.csv`: checkpoints of the original runs (`int_models/`, every 100 iterations)
  re-evaluated with protocol A (`scripts/eval_spinkick_randstart_et.sh`, test configs
  `data/envs/deepmimic_humanoid_{spinkick,sideflip}_test_randstart_et_env.yaml`).
  Columns: cond, seed, iter, samples, mean_return, normalized_return, mean_ep_len, episodes.
  `sideflip_frsi_orig_*` = the original sideflip FRSI checkpoints.
- `sideflip_retrained/{frsi,rsi}_randet/`: sideflip FRSI and uniform RSI retrained on a new pod
  with protocol A at test time (`data/envs/deepmimic_humanoid_sideflip_{frsi,rsi}_randet_env.yaml`);
  `log.txt` holds the curves. Checkpoints are not committed.
- `eval/summary_randstart_et.md`: summary table; `figures/compare_randstart_et.{png,pdf}`: curves
  (left: protocol A incl. Jeremy's Newton RSI/RC logs; right: protocol B for reference).
  Produced by `scripts/compare_randstart_et.py` (reads the local `output/` copies of these files and
  of the original runs).
- `pod_logs/`: logs of the evaluation and retraining jobs.

## Main findings
1. **FRSI vs uniform RSI** (same training batch, protocol A):
   sideflip: FRSI learns faster (+0.03 to +0.04 at 131M samples in both batches) but ends about equal
   (+0.004 old batch, +0.011 new batch); spinkick: no difference. Same conclusion as with protocol B.
2. **Batch effect:** the same configuration retrained on a new pod scored +0.03 to +0.04 higher
   for both RSI and FRSI (sideflip), with identical code and configs. Differences between runs done
   in different batches must exceed this to be meaningful.
3. **Engine (Isaac Gym vs Newton):** our uniform RSI is 0.02 to 0.06 above Jeremy's Newton RSI,
   which is the same size as the batch effect, so the engine effect is inconclusive.
4. **No RSI** drops sharply under protocol A (sideflip 0.831 -> 0.436 for the same checkpoints),
   because it is tested from mid-motion states it never trained from. Protocol A is not suited to
   compare RSI with no RSI.
5. **RC** (Jeremy) uses its curriculum phase as test start, and t = 0 once the curriculum reaches
   stage 0, so its curve is not measured under protocol A and is not directly comparable.
