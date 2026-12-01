"""Poster figure for section 2: "RSI makes learning faster".

Normalized test return (start at t=0, no early termination) vs. training samples,
No RSI vs. uniform RSI, spinkick | sideflip, mean +/- std over 3 seeds (Isaac Gym runs).
An arrow at return 0.6 shows how many fewer samples RSI needs.

Run from the repo root:
    python poster/scripts/plot_rsi_speed.py
Writes poster/figs/rsi_speed.svg
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
from plot_rsi_results import load_runs  # noqa: E402

# Poster palette (keep in sync with main.typ)
C_NORSI = "#44444d"
C_RSI = "#009a93"
INK = "#1f1f24"
MUTED = "#8a8a92"
C_GAIN = "#b0303f"  # annotation color for the samples-saved arrow (not a method color)

HORIZON = 300  # 10 s test episodes at 30 Hz
THRESH = 0.6
MOTIONS = [("spinkick", "Spinkick"), ("sideflip", "Sideflip")]
# direct-label placement per motion: cond -> (x [M samples], y offset from the curve, ha, va)
LABELS = {
    "spinkick": {"rsi": (75, 0.04, "right", "bottom"), "norsi": (250, -0.08, "center", "top")},
    "sideflip": {"rsi": (75, 0.04, "right", "bottom"), "norsi": (100, -0.09, "left", "top")},
}

MM = 1 / 25.4
plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Helvetica", "Arial"],
    "font.size": 22,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelcolor": INK,
    "ytick.labelcolor": INK,
    "axes.linewidth": 1.0,
    "svg.fonttype": "path",
})


def mean_std(seeds):
    logs = list(seeds.values())
    n = min(len(l["Samples"]) for l in logs)
    x = logs[0]["Samples"][:n] / 1e6
    ys = np.stack([l["Normalized_Test_Return"][:n] for l in logs])
    return x, ys.mean(0), ys.std(0), ys


def samples_to(x, ys, th):
    """Per-seed first logged sample count reaching th, averaged over seeds."""
    out = []
    for y in ys:
        idx = np.where(y >= th)[0]
        out.append(x[idx[0]] if len(idx) else np.nan)
    return float(np.nanmean(out))


def main():
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 108 * MM), sharey=True)
    for ax, (motion, title) in zip(axes, MOTIONS):
        runs = load_runs(os.path.join("poster", "data", "isaacgym", motion), HORIZON)
        res = {}
        for cond, color, label in [("rsi", C_RSI, "RSI (uniform start)"), ("norsi", C_NORSI, "No RSI (start at t = 0)")]:
            x, m, s, ys = mean_std(runs[cond])
            ax.fill_between(x, m - s, m + s, color=color, alpha=0.18, lw=0)
            ax.plot(x, m, color=color, lw=3.2, label=label, solid_capstyle="round")
            res[cond] = (x, ys)

        # samples-to-threshold arrow
        x_rsi = samples_to(*res["rsi"], THRESH)
        x_no = samples_to(*res["norsi"], THRESH)
        gain = 1 - x_rsi / x_no
        ax.axhline(THRESH, color=MUTED, lw=1, ls=(0, (4, 4)), zorder=0)
        ax.annotate("", xy=(x_rsi, THRESH), xytext=(x_no, THRESH),
                    arrowprops=dict(arrowstyle="<|-|>", color=C_GAIN, lw=2.2, mutation_scale=20,
                                    shrinkA=0, shrinkB=0))
        ax.text(x_no + 7, THRESH, f"−{gain:.0%} samples",
                ha="left", va="center", fontsize=22, fontweight="bold", color=C_GAIN)

        ax.set_title(title, loc="left", fontsize=26, fontweight="bold", color=INK, pad=10)
        ax.set_xlim(0, 300)
        ax.set_ylim(0.15, 1.0)
        ax.set_xticks([0, 100, 200, 300])
        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xlabel("Training samples [M]")
        ax.grid(axis="y", color="#e6e6ea", lw=1)
        ax.spines[["top", "right"]].set_visible(False)

        print(f"{motion}: to {THRESH}: RSI {x_rsi:.1f}M, No RSI {x_no:.1f}M ({gain:.0%} fewer); "
              f"final RSI {res['rsi'][1][:, -5:].mean():.3f}, No RSI {res['norsi'][1][:, -5:].mean():.3f}")

    axes[0].set_ylabel("Normalized test return")
    # one shared legend above both panels
    handles, labels = axes[0].get_legend_handles_labels()
    from matplotlib.patches import Patch
    handles.append(Patch(facecolor=MUTED, alpha=0.3, edgecolor="none"))
    labels.append("mean ± std, 3 seeds")
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False, fontsize=20,
               handlelength=1.6, columnspacing=1.6, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(w_pad=2.5, rect=(0, 0, 1, 0.9))
    out = os.path.join("poster", "figs", "rsi_speed.svg")
    fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


if __name__ == "__main__":
    main()
