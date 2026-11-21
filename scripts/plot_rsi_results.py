"""Plot the RSI ablation results produced by scripts/run_rsi_experiment.sh.

Expects the layout  <root>/<condition>/seed<k>/log.txt  (MimicKit text log; runs
that are still in progress are fine). For each metric, draws the mean over seeds
with a +/- 1 std band and the individual seeds as thin lines, and prints a summary
of the final values.

Only needs numpy + matplotlib, so it can run on a laptop after copying `output/`:
    python scripts/plot_rsi_results.py --root output/rsi_backflip --out figures/
"""
import argparse
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

COND_STYLE = {
    "norsi": dict(label="No RSI (start at t=0)", color="#d62728"),
    "rsi": dict(label="Uniform-time RSI", color="#1f77b4"),
}
# (log key, axis label). Missing keys are skipped.
METRICS = [
    ("Test_Return", "Test return (episodes start at t=0)"),
    ("Test_Episode_Length", "Test episode length [steps]"),
    ("Body_Pos_Err", "Test body position error [m]"),
    ("Train_Return", "Train return"),
]


def read_log(path):
    """Parse a MimicKit log.txt (whitespace-separated, rows end with '\\r')."""
    with open(path, "r", newline="") as f:
        lines = [l for l in re.split(r"[\r\n]+", f.read()) if l.strip()]
    if len(lines) < 2:
        return None
    header = lines[0].split()
    rows = []
    for line in lines[1:]:
        vals = line.split()
        if len(vals) != len(header):
            continue  # partially written line
        try:
            rows.append([float(v) for v in vals])
        except ValueError:
            continue
    if not rows:
        return None
    data = np.asarray(rows)
    return {k: data[:, i] for i, k in enumerate(header)}


def load_runs(root):
    runs = {}  # cond -> {seed_name: log dict}
    for cond in sorted(os.listdir(root)):
        cond_dir = os.path.join(root, cond)
        if not os.path.isdir(cond_dir):
            continue
        for seed in sorted(os.listdir(cond_dir)):
            log_path = os.path.join(cond_dir, seed, "log.txt")
            if os.path.isfile(log_path):
                log = read_log(log_path)
                if log is not None and "Samples" in log:
                    runs.setdefault(cond, {})[seed] = log
    return runs


def smooth(y, window):
    if window <= 1 or len(y) < window:
        return y
    kernel = np.ones(window) / window
    padded = np.concatenate([np.full(window - 1, y[0]), y])
    return np.convolve(padded, kernel, mode="valid")


def stack(seed_logs, key, window):
    """Align seeds on the shortest run (all seeds share the same Samples grid)."""
    logs = [l for l in seed_logs.values() if key in l]
    if not logs:
        return None, None
    n = min(len(l[key]) for l in logs)
    x = logs[0]["Samples"][:n]
    ys = np.stack([smooth(l[key][:n], window) for l in logs])
    return x, ys


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default="output/rsi_backflip")
    parser.add_argument("--out", default="figures")
    parser.add_argument("--smooth", type=int, default=1,
                        help="moving-average window in log points (1 = none)")
    parser.add_argument("--last", type=int, default=5,
                        help="number of final log points averaged in the summary")
    args = parser.parse_args()

    runs = load_runs(args.root)
    if not runs:
        raise SystemExit(f"No runs with a log.txt found under {args.root}")
    for cond, seeds in runs.items():
        print(f"{cond}: {len(seeds)} run(s): {', '.join(seeds)}")

    metrics = [(k, lab) for k, lab in METRICS
               if any(k in log for seeds in runs.values() for log in seeds.values())]
    fig, axes = plt.subplots(1, len(metrics), figsize=(4.6 * len(metrics), 3.6))
    axes = np.atleast_1d(axes)

    for ax, (key, ylabel) in zip(axes, metrics):
        for cond, seeds in runs.items():
            style = COND_STYLE.get(cond, dict(label=cond, color=None))
            x, ys = stack(seeds, key, args.smooth)
            if x is None:
                continue
            x_m = x / 1e6
            mean = ys.mean(axis=0)
            line, = ax.plot(x_m, mean, color=style["color"],
                            label=f"{style['label']} (n={len(ys)})")
            if len(ys) > 1:
                std = ys.std(axis=0)
                ax.fill_between(x_m, mean - std, mean + std, color=line.get_color(), alpha=0.2)
                for y in ys:
                    ax.plot(x_m, y, color=line.get_color(), alpha=0.25, linewidth=0.7)
        ax.set_xlabel("Samples [millions]")
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.3)
    axes[0].legend(loc="best", fontsize=8)
    fig.suptitle("DeepMimic backflip: effect of reference state initialization")
    fig.tight_layout()

    os.makedirs(args.out, exist_ok=True)
    for ext in ("png", "pdf"):
        path = os.path.join(args.out, f"rsi_backflip.{ext}")
        fig.savefig(path, dpi=200)
        print(f"saved {path}")

    print(f"\nFinal values (mean over the last {args.last} log points, then mean +/- std over seeds):")
    for key, _ in metrics:
        for cond, seeds in runs.items():
            finals = [np.mean(l[key][-args.last:]) for l in seeds.values() if key in l]
            if finals:
                print(f"  {key:<22} {cond:<6} {np.mean(finals):10.3f} +/- {np.std(finals):.3f}"
                      f"  (n={len(finals)})")


if __name__ == "__main__":
    main()
