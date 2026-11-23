"""Plot the RSI ablation results produced by scripts/run_rsi_experiment.sh.

Expects the layout  <root>/<condition>/seed<k>/log.txt  (MimicKit text log; runs
that are still in progress are fine). For each metric, draws the mean over seeds
with a +/- 1 std band and the individual seeds as thin lines, and prints a summary
of the final values.

The first panel shows the normalized test return (Test_Return / horizon steps, with
per-step reward in [0, 1]) next to the values reported in Table 5 of the DeepMimic
paper (dashed lines). This is only meaningful when test episodes always last the full
horizon, i.e. with test_enable_early_termination: False (our env configs).

For runs with failure-prioritized RSI (logged Rsi_Fail_XX / Rsi_Prob_XX columns), a
second figure shows the per-phase failure rate and start-bin sampling probability over
training (mean over seeds).

Only needs numpy + matplotlib, so it can run on a laptop after copying `output/`:
    python scripts/plot_rsi_results.py --root output/rsi_spinkick --motion spinkick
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
    "frsi": dict(label="Failure-prioritized RSI", color="#2ca02c"),
}
# Table 5 of Peng et al. 2018 (DeepMimic): normalized average return, evaluated from a
# fixed initial state with early termination disabled. "rsi" = RSI + ET, "norsi" = ET only.
# Clip lengths in seconds (DeepMimic / MimicKit humanoid motions), y axis of the heatmaps.
MOTION_LENGTHS = {"spinkick": 1.28, "backflip": 1.75, "sideflip": 2.44, "walk": 1.27}

PAPER_TABLE5 = {
    "backflip": {"rsi": 0.791, "norsi": 0.730},
    "sideflip": {"rsi": 0.823, "norsi": 0.717},
    "spinkick": {"rsi": 0.848, "norsi": 0.858},
    "walk": {"rsi": 0.980, "norsi": 0.981},
}
NORM_KEY = "Normalized_Test_Return"
# (log key, axis label). Missing keys are skipped.
METRICS = [
    (NORM_KEY, "Normalized test return\n(start at t=0, no early termination)"),
    ("Test_Return", "Test return"),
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


def add_normalized_return(log, horizon_steps):
    if "Test_Return" in log:
        log[NORM_KEY] = log["Test_Return"] / horizon_steps
    return log


def load_runs(root, horizon_steps):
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
                    runs.setdefault(cond, {})[seed] = add_normalized_return(log, horizon_steps)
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


def samples_to_reach(log, key, threshold):
    """First logged sample count at which `key` >= threshold (nan if never)."""
    idx = np.where(log[key] >= threshold)[0]
    return log["Samples"][idx[0]] if len(idx) else np.nan


def rsi_columns(log, prefix):
    cols = sorted(k for k in log if k.startswith(prefix))
    return np.stack([log[k] for k in cols], axis=0) if cols else None  # [bins, T]


def plot_rsi_heatmaps(runs, motion, motion_length, out_dir):
    for cond, seeds in runs.items():
        logs = [l for l in seeds.values() if "Rsi_Prob_00" in l]
        if not logs:
            continue
        n = min(len(l["Samples"]) for l in logs)
        x = logs[0]["Samples"][:n] / 1e6
        fail = np.mean([rsi_columns(l, "Rsi_Fail_")[:, :n] for l in logs], axis=0)
        prob = np.mean([rsi_columns(l, "Rsi_Prob_")[:, :n] for l in logs], axis=0)
        num_bins = fail.shape[0]

        fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
        for ax, data, title, cmap in [(axes[0], fail, "Failure rate within horizon", "magma"),
                                      (axes[1], prob * num_bins, "Start-bin probability x num_bins\n(1 = uniform)", "viridis")]:
            im = ax.imshow(data, aspect="auto", origin="lower", cmap=cmap,
                           extent=[x[0], x[-1], 0, motion_length])
            ax.set_xlabel("Samples [millions]")
            ax.set_ylabel("Start phase in the clip [s]")
            ax.set_title(title, fontsize=10)
            fig.colorbar(im, ax=ax)
        style = COND_STYLE.get(cond, dict(label=cond))
        fig.suptitle(f"{motion}: {style['label']} (mean over {len(logs)} seed(s), {num_bins} bins)")
        fig.tight_layout()
        for ext in ("png", "pdf"):
            path = os.path.join(out_dir, f"rsi_{motion}_{cond}_heatmap.{ext}")
            fig.savefig(path, dpi=200)
            print(f"saved {path}")
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default="output/rsi_spinkick")
    parser.add_argument("--motion", default="spinkick",
                        help="motion name, used for the title and the paper reference values")
    parser.add_argument("--horizon_steps", type=float, default=300,
                        help="test episode length in steps (episode_length 10 s x 30 Hz)")
    parser.add_argument("--out", default="figures")
    parser.add_argument("--smooth", type=int, default=1,
                        help="moving-average window in log points (1 = none)")
    parser.add_argument("--last", type=int, default=5,
                        help="number of final log points averaged in the summary")
    parser.add_argument("--thresholds", type=float, nargs="+", default=[0.6, 0.8, 0.85],
                        help="normalized-return levels for the samples-to-threshold summary")
    parser.add_argument("--motion_length", type=float, default=None,
                        help="clip length in seconds (y axis of the RSI heatmaps); "
                             "default: looked up from --motion in MOTION_LENGTHS")
    args = parser.parse_args()

    if args.motion_length is None:
        args.motion_length = MOTION_LENGTHS.get(args.motion, 1.0)
    runs = load_runs(args.root, args.horizon_steps)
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
        if key == NORM_KEY:
            for cond, val in PAPER_TABLE5.get(args.motion, {}).items():
                if cond in runs:
                    ax.axhline(val, color=COND_STYLE[cond]["color"], linestyle="--", linewidth=1,
                               label=f"Paper Table 5: {COND_STYLE[cond]['label']} = {val}")
            ax.set_ylim(0, 1)
            ax.legend(loc="lower right", fontsize=7)
        ax.set_xlabel("Samples [millions]")
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.3)
    if metrics[0][0] != NORM_KEY:
        axes[0].legend(loc="best", fontsize=8)
    fig.suptitle(f"DeepMimic {args.motion}: effect of reference state initialization")
    fig.tight_layout()

    os.makedirs(args.out, exist_ok=True)
    for ext in ("png", "pdf"):
        path = os.path.join(args.out, f"rsi_{args.motion}.{ext}")
        fig.savefig(path, dpi=200)
        print(f"saved {path}")

    print(f"\nFinal values (mean over the last {args.last} log points, then mean +/- std over seeds):")
    for key, _ in metrics:
        for cond, seeds in runs.items():
            finals = [np.mean(l[key][-args.last:]) for l in seeds.values() if key in l]
            if finals:
                paper = PAPER_TABLE5.get(args.motion, {}).get(cond) if key == NORM_KEY else None
                ref = f"   paper: {paper}" if paper is not None else ""
                print(f"  {key:<24} {cond:<6} {np.mean(finals):10.3f} +/- {np.std(finals):.3f}"
                      f"  (n={len(finals)}){ref}")

    if any(NORM_KEY in l for seeds in runs.values() for l in seeds.values()):
        print("\nSamples [millions] to first reach a normalized test return (mean +/- std over seeds;"
              " runs that never reach it are excluded and counted):")
        for th in args.thresholds:
            for cond, seeds in runs.items():
                vals = np.array([samples_to_reach(l, NORM_KEY, th) for l in seeds.values()]) / 1e6
                ok = vals[~np.isnan(vals)]
                txt = f"{ok.mean():8.1f} +/- {ok.std():5.1f}" if len(ok) else "     never      "
                print(f"  >= {th:<5} {cond:<6} {txt}  ({len(ok)}/{len(vals)} runs reached)")

    plot_rsi_heatmaps(runs, args.motion, args.motion_length, args.out)


if __name__ == "__main__":
    main()
