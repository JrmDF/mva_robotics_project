| motion | method | engine | seeds | final (last 5 evals ≤300M) | @66M | @131M | @197M | @300M | M samples to 0.6 | M samples to 0.8 |
|---|---|---|---|---|---|---|---|---|---|---|
| spinkick | FRSI (ours) | Isaac Gym | 3 | 0.912 ± 0.004 | 0.639 | 0.843 | 0.894 | 0.915 | 66 ± 0 | 114 ± 6 |
| spinkick | uniform RSI (ours) | Isaac Gym | 3 | 0.914 ± 0.002 | 0.642 | 0.841 | 0.894 | 0.918 | 66 ± 0 | 118 ± 11 |
| spinkick | no RSI (ours) | Isaac Gym | 3 | 0.788 ± 0.011 | 0.173 | 0.717 | 0.781 | 0.791 | 105 ± 0 | 236 (1/3 reach) |
| spinkick | uniform RSI (Jeremy) | Newton | 3 | 0.885 ± 0.000 | 0.632 | 0.793 | 0.859 | 0.891 | 66 ± 0 | 144 ± 0 |
| spinkick | RC (Jeremy) | Newton | 3 | 0.877 ± 0.001 | 0.146 | 0.751 | 0.842 | 0.883 | 83 ± 6 | 166 ± 6 |
| sideflip | FRSI (ours), retrained | Isaac Gym | 3 | 0.826 ± 0.002 | 0.269 | 0.750 | 0.800 | 0.831 | 92 ± 0 | 210 ± 11 |
| sideflip | FRSI (ours), original ckpts | Isaac Gym | 3 | 0.788 ± 0.013 | 0.285 | 0.686 | 0.743 | 0.788 | 92 ± 0 | 262 (1/3 reach) |
| sideflip | uniform RSI (ours), retrained | Isaac Gym | 3 | 0.815 ± 0.003 | 0.292 | 0.712 | 0.791 | 0.821 | 92 ± 0 | 227 ± 16 |
| sideflip | uniform RSI (ours) | Isaac Gym | 3 | 0.784 ± 0.006 | 0.294 | 0.653 | 0.736 | 0.788 | 109 ± 12 | 288 (1/3 reach) |
| sideflip | no RSI (ours) | Isaac Gym | 3 | 0.436 ± 0.059 | 0.074 | 0.356 | 0.394 | 0.442 | never | never |
| sideflip | uniform RSI (Jeremy) | Newton | 3 | 0.759 ± 0.006 | 0.125 | 0.640 | 0.723 | 0.769 | 122 ± 6 | never |
| sideflip | RC (Jeremy) | Newton | 3 | 0.820 ± 0.021 | 0.014 | 0.259 | 0.770 | 0.836 | 144 ± 0 | 236 ± 28 |
