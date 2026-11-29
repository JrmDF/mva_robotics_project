#!/usr/bin/env python3
"""
For each motion, plot the test return vs. the number of samples,
RSI vs. RC, as mean +- standard deviation over seeds.

Expected log layout (can be changed with --pattern):
    <root>/<motion>/<method>/seed_*/log.txt
e.g. backflip/rsi/seed_0/log.txt, backflip/rc/seed_1/log.txt, ...
By default, <root> is the folder containing this script (put it in the outputs folder).

Usage:
    python plot_learning_curves.py
    python plot_learning_curves.py --root path/to/outputs --motions backflip sideflip spinkick
    python plot_learning_curves.py --pattern "out/{motion}_{method}_s*/log.txt"
"""
import argparse
import glob
import io
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

COLORS = {"rsi": "tab:orange", "rc": "tab:blue"}
LABELS = {"rsi": "RSI + ET", "rc": "RC + ET"}


def read_log(path):
    """Read a log.txt (rows separated by \\r, columns separated by 2+ spaces)."""
    with open(path, "r") as f:
        txt = f.read().replace("\r", "\n")
    lines = [l for l in txt.splitlines() if l.strip()]
    df = pd.read_csv(io.StringIO("\n".join(lines)), sep=r"\s{2,}", engine="python")
    df.columns = [c.strip() for c in df.columns]
    return df


def load_runs(pattern, motion, method):
    full_pattern = pattern.format(motion=motion, method=method)
    paths = sorted(glob.glob(full_pattern))
    if not paths:
        print(f"[warn] no file found for {motion}/{method}; searched pattern: {os.path.abspath(full_pattern)}")
    runs = []
    for p in paths:
        try:
            df = read_log(p)
            df = df[["Samples", "Test_Return"] + (["Rc_Stage"] if "Rc_Stage" in df.columns else [])]
            df = df.dropna(subset=["Samples", "Test_Return"]).sort_values("Samples")
            runs.append(df.reset_index(drop=True))
        except Exception as e:
            print(f"[warn] could not read {p}: {e}")
    print(f"{motion}/{method}: {len(runs)} run(s) -> {[os.path.dirname(p) for p in paths]}")
    return runs


def mean_std_on_grid(runs, grid, norm):
    curves = np.stack([np.interp(grid, r["Samples"].values, r["Test_Return"].values / norm)
                       for r in runs])
    mean = curves.mean(axis=0)
    std = curves.std(axis=0, ddof=1) if len(runs) > 1 else np.zeros_like(mean)
    return mean, std


def rc_stage_samples(runs):
    """Mean number of samples at which RC reaches its last stage (start at t=0)."""
    vals = []
    for r in runs:
        if "Rc_Stage" not in r.columns:
            continue
        last = r["Rc_Stage"].max()
        hit = r[r["Rc_Stage"] >= last]
        if len(hit) > 0:
            vals.append(hit["Samples"].iloc[0])
    return float(np.mean(vals)) if vals else None


def plot_motion(ax, motion, data, norm, n_points, show_rc_marker, max_samples):
    last_samples = [r["Samples"].max() for runs in data.values() for r in runs]
    if not last_samples:
        ax.set_title(f"{motion} (no data)")
        return
    # common grid: no extrapolation beyond the shortest run,
    # capped at max_samples
    grid = np.linspace(0.0, min(min(last_samples), max_samples), n_points)

    for method, runs in data.items():
        if not runs:
            continue
        mean, std = mean_std_on_grid(runs, grid, norm)
        ax.plot(grid, mean, color=COLORS[method], label=f"{LABELS[method]} (n={len(runs)})")
        ax.fill_between(grid, mean - std, mean + std, color=COLORS[method], alpha=0.2)

    if show_rc_marker and data.get("rc"):
        x = rc_stage_samples(data["rc"])
        if x is not None and x <= grid[-1]:
            ax.axvline(x, color=COLORS["rc"], linestyle="--", alpha=0.6,
                       label="RC reaches t=0")

    ax.set_title(motion)
    ax.set_xlabel("Samples")
    ax.set_ylabel("Test return (normalized)")
    ax.set_xlim(0, grid[-1])
    ax.set_ylim(0, 1.0)
    ax.ticklabel_format(axis="x", style="sci", scilimits=(0, 0))
    ax.grid(alpha=0.3)
    ax.legend(loc="lower right")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)),
                    help="folder containing <motion>/<method>/seed_*/log.txt (default: script folder)")
    ap.add_argument("--pattern", default=None,
                    help="glob pattern with {motion} and {method}; "
                         "default: <root>/{motion}/{method}/seed_*/log.txt")
    ap.add_argument("--motions", nargs="+", default=["backflip", "sideflip", "spinkick"])
    ap.add_argument("--methods", nargs="+", default=["rsi", "rc"])
    ap.add_argument("--norm", type=float, default=300.0,
                    help="divisor of the test return (= episode length if max reward per step is 1)")
    ap.add_argument("--max_samples", type=float, default=4e8,
                    help="maximum number of samples shown (default: 4e8)")
    ap.add_argument("--n_points", type=int, default=400)
    ap.add_argument("--no_rc_marker", action="store_true",
                    help="do not draw the vertical line where RC reaches t=0")
    ap.add_argument("--out_dir", default=None,
                    help="output folder for the figures (default: <root>/figures)")
    args = ap.parse_args()

    pattern = args.pattern or os.path.join(args.root, "{motion}", "{method}", "seed_*", "log.txt")
    if args.out_dir is None:
        args.out_dir = os.path.join(args.root, "figures")
    os.makedirs(args.out_dir, exist_ok=True)

    all_data = {}
    for motion in args.motions:
        all_data[motion] = {m: load_runs(pattern, motion, m) for m in args.methods}

    n_runs = sum(len(r) for d in all_data.values() for r in d.values())
    if n_runs == 0:
        print("\nNo log found. Current directory:", os.getcwd())
        print("Check the folder layout (e.g. with: dir /s /b log.txt), then adjust --root or --pattern.")
        raise SystemExit(1)

    # one figure per motion
    for motion, data in all_data.items():
        fig, ax = plt.subplots(figsize=(6, 4.5))
        plot_motion(ax, motion, data, args.norm, args.n_points, not args.no_rc_marker, args.max_samples)
        fig.tight_layout()
        path = os.path.join(args.out_dir, f"{motion}_rsi_vs_rc.png")
        fig.savefig(path, dpi=200)
        plt.close(fig)
        print("saved", path)

    # combined figure
    fig, axes = plt.subplots(1, len(args.motions), figsize=(5.5 * len(args.motions), 4.5), squeeze=False)
    for ax, (motion, data) in zip(axes[0], all_data.items()):
        plot_motion(ax, motion, data, args.norm, args.n_points, not args.no_rc_marker, args.max_samples)
    fig.tight_layout()
    path = os.path.join(args.out_dir, "all_motions_rsi_vs_rc.png")
    fig.savefig(path, dpi=200)
    print("saved", path)


if __name__ == "__main__":
    main()
