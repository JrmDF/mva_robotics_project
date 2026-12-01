"""Figures for the restructured shared poster (main.typ).

  figs/rsi_two_tests.svg  No RSI vs RSI, both test protocols in one plot:
                          solid = test from t=0, no ET (paper ablation; training logs)
                          dashed = random start, ET on (paper main results; re-evaluated checkpoints)
  figs/fall_signal.svg    FRSI: fall rate of the hardest / mean phase bin vs. body position error
  figs/rc_schedule.svg    RC (Newton): where the curriculum starts episodes over training, 3 motions

Run from the repo root:
    python poster/scripts/plot_main_v2.py
"""
import csv
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
from plot_rsi_results import load_runs, read_log  # noqa: E402

C = {"norsi": "#44444d", "rsi": "#009a93", "frsi": "#5b2a86", "rc": "#e07b00"}
INK, MUTED, GAIN = "#1f1f24", "#8a8a92", "#b0303f"
MM = 1 / 25.4
HORIZON = 300
DATA = os.path.join("poster", "data")
FIGS = os.path.join("poster", "figs")
MOTIONS = [("spinkick", "Spinkick"), ("sideflip", "Sideflip")]

plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Helvetica", "Arial"],
    "font.size": 20,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "xtick.labelcolor": INK, "ytick.labelcolor": INK,
    "axes.linewidth": 1.0, "svg.fonttype": "path",
})


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e6e6ea", lw=1)
    ax.set_xlim(0, 300)
    ax.set_xticks([0, 100, 200, 300])


def stack_logs(seeds, key="Normalized_Test_Return"):
    logs = list(seeds.values())
    n = min(len(l["Samples"]) for l in logs)
    return logs[0]["Samples"][:n] / 1e6, np.stack([l[key][:n] for l in logs])


def stack_csv(path):
    rows = list(csv.DictReader(open(path)))
    xs, ys = None, []
    for s in sorted({r["seed"] for r in rows}):
        r = sorted((x for x in rows if x["seed"] == s), key=lambda x: float(x["samples"]))
        xs = np.array([float(x["samples"]) / 1e6 for x in r])
        ys.append([float(x["normalized_return"]) for x in r])
    n = min(len(y) for y in ys)
    return xs[:n], np.array([y[:n] for y in ys])


def first_reach(x, ys, th):
    return float(np.nanmean([x[np.argmax(y >= th)] if (y >= th).any() else np.nan for y in ys]))


def rsi_two_tests():
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 104 * MM), sharey=True)
    for ax, (motion, title) in zip(axes, MOTIONS):
        runs = load_runs(os.path.join(DATA, "isaacgym", motion), HORIZON)
        res = {}
        for cond in ["norsi", "rsi"]:
            x, ys = stack_logs(runs[cond])
            m, s = ys.mean(0), ys.std(0)
            ax.fill_between(x, m - s, m + s, color=C[cond], alpha=0.15, lw=0)
            ax.plot(x, m, color=C[cond], lw=3.2)
            res[cond] = (x, ys)
            xa, ya = stack_csv(os.path.join("results", "randstart_et", "eval", f"{motion}_{cond}_randstart_et.csv"))
            ax.plot(xa, ya.mean(0), color=C[cond], lw=2.6, ls=(0, (4, 2.5)))
        x_r, x_n = first_reach(*res["rsi"], 0.6), first_reach(*res["norsi"], 0.6)
        ax.axhline(0.6, color=MUTED, lw=1, ls=(0, (2, 3)), zorder=0)
        ax.annotate("", xy=(x_r, 0.6), xytext=(x_n, 0.6),
                    arrowprops=dict(arrowstyle="<|-|>", color=GAIN, lw=2.2, mutation_scale=18, shrinkA=0, shrinkB=0))
        pos = (296, 0.3, "right", "center") if motion == "spinkick" else (6, 0.98, "left", "top")
        ax.text(pos[0], pos[1], f"to 0.6: −{1 - x_r / x_n:.0%} samples", color=GAIN, fontsize=19,
                fontweight="bold", ha=pos[2], va=pos[3])
        ax.set_title(title, loc="left", fontsize=24, fontweight="bold", color=INK, pad=8)
        ax.set_ylim(0, 1.0)
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xlabel("Training samples [M]")
        style(ax)
    axes[1].annotate("No RSI from\nrandom starts", xy=(230, 0.42), xytext=(165, 0.2), fontsize=17, color=INK,
                     ha="center", va="center", arrowprops=dict(arrowstyle="->", color=INK, lw=1.4))
    axes[0].set_ylabel("Normalized test return")
    handles = [Line2D([], [], color=C["rsi"], lw=3.2), Line2D([], [], color=C["norsi"], lw=3.2),
               Line2D([], [], color=MUTED, lw=3), Line2D([], [], color=MUTED, lw=2.6, ls=(0, (4, 2.5)))]
    labels = ["RSI", "No RSI", "test from t = 0, no ET", "test from random start, ET on"]
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, fontsize=17,
               handlelength=1.8, columnspacing=1.4, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(w_pad=2.0, rect=(0, 0, 1, 0.9))
    fig.savefig(os.path.join(FIGS, "rsi_two_tests.svg"), transparent=True, bbox_inches="tight", pad_inches=0.02)


def fall_signal():
    fig, axes = plt.subplots(2, 2, figsize=(262 * MM, 96 * MM), sharex=True)
    for col, (motion, title) in enumerate(MOTIONS):
        logs = list(load_runs(os.path.join(DATA, "isaacgym", motion), HORIZON)["frsi"].values())
        n = min(len(l["Samples"]) for l in logs)
        x = logs[0]["Samples"][:n] / 1e6
        F = np.mean([np.stack([l[k][:n] for k in sorted(k for k in l if k.startswith("Rsi_Fail_"))]) for l in logs], 0)
        err = np.mean([l["Body_Pos_Err"][:n] for l in logs], 0)
        axes[0, col].plot(x, F.max(0), color=C["frsi"], lw=3, label="hardest phase")
        axes[0, col].plot(x, F.mean(0), color=C["frsi"], lw=2.2, ls=(0, (4, 2.5)), alpha=0.8, label="mean over phases")
        axes[0, col].set_ylim(0, 1.02)
        axes[0, col].set_yticks([0, 0.5, 1.0])
        axes[0, col].set_title(title, loc="left", fontsize=23, fontweight="bold", color=INK, pad=6)
        axes[1, col].plot(x, err, color=INK, lw=3)
        axes[1, col].set_ylim(0, None)
        axes[1, col].set_xlabel("Training samples [M]")
        for a in axes[:, col]:
            style(a)
    for a in (axes[0, 0], axes[1, 0]):
        a.axvline(30, color=MUTED, lw=1.3, ls=(0, (4, 4)), zorder=0)
    axes[0, 0].text(38, 0.55, "≈30M: no more falls", fontsize=17, color=INK, va="center")
    axes[1, 0].text(120, 0.3, "error still 0.48 m at 30M\n→ 0.03 m at 300M", fontsize=17, color=INK, va="center")
    axes[0, 1].text(295, 0.32, "hardest phase keeps\nfailing (≈19%)", fontsize=17, color=INK, ha="right", va="bottom")
    axes[0, 0].set_ylabel("Fall rate")
    axes[1, 0].set_ylabel("Error [m]")
    fig.align_ylabels(axes[:, 0])
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=2, frameon=False, fontsize=17, handlelength=2.2,
               columnspacing=2.0, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(w_pad=2.0, h_pad=0.6, rect=(0, 0, 1, 0.91))
    fig.savefig(os.path.join(FIGS, "fall_signal.svg"), transparent=True, bbox_inches="tight", pad_inches=0.02)


def rc_schedule():
    """Rc_Stage = N-1-stage, start phase t0/T = stage/N = (N-1-Rc_Stage)/N, N = 10."""
    N = 10
    fig, ax = plt.subplots(figsize=(262 * MM, 72 * MM))
    styles = {"spinkick": ("-", 3.2), "sideflip": ((0, (5, 2.5)), 3.0), "backflip": ((0, (1.5, 2)), 3.0)}
    for motion, label in [("backflip", "Backflip"), ("sideflip", "Sideflip"), ("spinkick", "Spinkick")]:
        paths = sorted(glob.glob(os.path.join(DATA, "rc_newton", motion, "seed*", "log.txt")))
        logs = [read_log(p) for p in paths]
        n = min(len(l["Samples"]) for l in logs)
        x = logs[0]["Samples"][:n] / 1e6
        phase = np.mean([(N - 1 - l["Rc_Stage"][:n]) / N for l in logs], 0)
        ls, lw = styles[motion]
        ax.step(x, phase, where="post", color=C["rc"], lw=lw, ls=ls, label=label)
        print(motion, "final start phase per seed:", [round((N - 1 - l["Rc_Stage"][n - 1]) / N, 2) for l in logs])
    ax.set_ylim(-0.03, 0.95)
    ax.set_yticks([0, 0.3, 0.6, 0.9])
    ax.set_yticklabels(["0", "0.3T", "0.6T", "0.9T"])
    ax.set_ylabel("Start $t_0$")
    ax.set_xlabel("Training samples [M]")
    ax.text(240, 0.26, "spinkick never reaches $t_0 = 0$", fontsize=17, color=INK, ha="center", va="bottom")
    ax.text(105, 0.62, "fast while the policy falls (short episodes),\nslow once episodes last the full 10 s", fontsize=17,
            color=INK, ha="left", va="center")
    style(ax)
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, frameon=False, fontsize=17, handlelength=2.4,
               columnspacing=2.0, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    fig.savefig(os.path.join(FIGS, "rc_schedule.svg"), transparent=True, bbox_inches="tight", pad_inches=0.02)


def rc_combined():
    """Top: normalized return (test 1) RC (Newton) vs RSI (Isaac Gym). Bottom: RC start t0/T."""
    N = 10
    fig, axes = plt.subplots(2, 2, figsize=(262 * MM, 112 * MM), sharex=True,
                             gridspec_kw=dict(height_ratios=[1.6, 1]))
    for col, (motion, title) in enumerate(MOTIONS):
        rsi = load_runs(os.path.join(DATA, "isaacgym", motion), HORIZON)["rsi"]
        logs = [read_log(p) for p in sorted(glob.glob(os.path.join(DATA, "rc_newton", motion, "seed*", "log.txt")))]
        for l in logs:
            l["Normalized_Test_Return"] = l["Test_Return"] / HORIZON
        rc = {i: l for i, l in enumerate(logs)}
        ax = axes[0, col]
        for seeds, c, lab, lw in [(rsi, C["rsi"], "RSI (Isaac Gym)", 3.2), (rc, C["rc"], "RC (Newton)", 3.2)]:
            x, ys = stack_logs(seeds)
            ax.fill_between(x, ys.mean(0) - ys.std(0), ys.mean(0) + ys.std(0), color=c, alpha=0.15, lw=0)
            ax.plot(x, ys.mean(0), color=c, lw=lw, label=lab)
        ax.set_ylim(0, 1.0)
        ax.set_yticks([0, 0.5, 1.0])
        ax.set_title(title, loc="left", fontsize=23, fontweight="bold", color=INK, pad=6)
        x, st = stack_logs(rc, "Rc_Stage")
        for y in st:
            axes[1, col].step(x, (N - 1 - y) / N, where="post", color=C["rc"], lw=2.2, alpha=0.75)
        axes[1, col].set_ylim(-0.04, 0.95)
        axes[1, col].set_yticks([0, 0.45, 0.9])
        axes[1, col].set_yticklabels(["0", "0.45T", "0.9T"])
        axes[1, col].set_xlabel("Training samples [M]")
        for a in axes[:, col]:
            style(a)
    axes[0, 0].set_ylabel("Return")
    axes[1, 0].set_ylabel("RC start $t_0$")
    fig.align_ylabels(axes[:, 0])
    axes[1, 0].text(296, 0.6, "stuck at 0.1T (3/3 seeds)", fontsize=16, color=INK, ha="right", va="bottom")
    axes[1, 1].text(296, 0.7, "reaches 0 at 131M (2/3 seeds)", fontsize=15, color=INK, ha="right", va="bottom")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=2, frameon=False, fontsize=17, handlelength=2.0,
               columnspacing=2.0, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(w_pad=2.0, h_pad=0.5, rect=(0, 0, 1, 0.92))
    fig.savefig(os.path.join(FIGS, "rc_combined.svg"), transparent=True, bbox_inches="tight", pad_inches=0.02)


if __name__ == "__main__":
    rc_combined()
    rsi_two_tests()
    fall_signal()
    rc_schedule()
    print("wrote figs/rsi_two_tests.svg, figs/fall_signal.svg, figs/rc_schedule.svg")
