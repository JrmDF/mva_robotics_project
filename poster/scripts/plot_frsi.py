"""Poster figures for section 3: failure-prioritized RSI (FRSI).

1. figs/frsi_where.svg  — where FRSI starts training episodes, spinkick | sideflip:
   start-bin probability relative to uniform RSI (mean over 3 seeds) over training.
2. figs/frsi_curves.svg — normalized test return (start at t=0, no ET), uniform RSI vs. FRSI,
   spinkick | sideflip, mean +/- std over 3 seeds.

Run from the repo root:
    python poster/scripts/plot_frsi.py
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Patch
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
from plot_rsi_results import load_runs, MOTION_LENGTHS  # noqa: E402

C_RSI = "#009a93"
C_FRSI = "#5b2a86"
INK = "#1f1f24"
MUTED = "#8a8a92"
HORIZON = 300
MM = 1 / 25.4
MOTIONS = [("spinkick", "Spinkick"), ("sideflip", "Sideflip")]

plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Helvetica", "Arial"],
    "font.size": 20,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelcolor": INK,
    "ytick.labelcolor": INK,
    "axes.linewidth": 1.0,
    "svg.fonttype": "path",
})


def frsi_probs(motion):
    runs = load_runs(os.path.join("poster", "data", "isaacgym", motion), HORIZON)["frsi"]
    probs = []
    for log in runs.values():
        cols = sorted(k for k in log if k.startswith("Rsi_Prob_"))
        probs.append(np.stack([log[k] for k in cols]))  # [K, n]
    n = min(p.shape[1] for p in probs)
    P = np.mean([p[:, :n] for p in probs], axis=0)
    x = list(runs.values())[0]["Samples"][:n] / 1e6
    return x, P * P.shape[0]  # relative to uniform


def plot_where():
    cmap = LinearSegmentedColormap.from_list("v", ["#ffffff", "#e9e1f2", "#b79ad6", C_FRSI, "#2e1048"])
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 86 * MM))
    notes = {
        "spinkick": "falls vanish after ≈30M;\nbrief re-focus at 60–110M",
        "sideflip": "airborne phase stays\nover-sampled",
    }
    for ax, (motion, title) in zip(axes, MOTIONS):
        T = MOTION_LENGTHS[motion]
        x, rel = frsi_probs(motion)
        K = rel.shape[0]
        dx = np.diff(x).mean()
        xe = np.clip(np.concatenate([[x[0] - dx / 2], (x[1:] + x[:-1]) / 2, [x[-1] + dx / 2]]), 0, None)
        ye = np.linspace(0, T, K + 1)
        mesh = ax.pcolormesh(xe, ye, rel, cmap=cmap, vmin=0.5, vmax=2.5, shading="flat", rasterized=True)
        ax.set_xlim(0, 300)
        ax.set_ylim(0, T)
        ax.set_xticks([0, 100, 200, 300])
        ax.set_xlabel("Training samples [M]")
        ax.set_title(title, loc="left", fontsize=24, fontweight="bold", color=INK, pad=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.text(295, T * 0.97, notes[motion], ha="right", va="top", fontsize=17, color=INK)
    axes[0].set_ylabel("Start $t_0$ in clip [s]")
    fig.tight_layout(w_pad=1.5, rect=(0, 0, 0.9, 1))
    cax = fig.add_axes([0.915, 0.25, 0.018, 0.62])
    cb = fig.colorbar(mesh, cax=cax, ticks=[0.5, 1, 1.5, 2, 2.5])
    cb.set_label("× uniform", fontsize=17)
    cb.ax.tick_params(labelsize=16)
    cb.outline.set_visible(False)
    out = os.path.join("poster", "figs", "frsi_where.svg")
    fig.savefig(out, transparent=True, dpi=200, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


def mean_std(seeds):
    logs = list(seeds.values())
    n = min(len(l["Samples"]) for l in logs)
    x = logs[0]["Samples"][:n] / 1e6
    ys = np.stack([l["Normalized_Test_Return"][:n] for l in logs])
    return x, ys


def plot_curves():
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 98 * MM), sharey=True)
    for ax, (motion, title) in zip(axes, MOTIONS):
        runs = load_runs(os.path.join("poster", "data", "isaacgym", motion), HORIZON)
        for cond, color, label in [("rsi", C_RSI, "RSI (uniform start)"), ("frsi", C_FRSI, "FRSI (ours)")]:
            x, ys = mean_std(runs[cond])
            m, s = ys.mean(0), ys.std(0)
            ax.fill_between(x, m - s, m + s, color=color, alpha=0.16, lw=0)
            # RSI drawn wide underneath, FRSI thin on top, so overlapping curves stay visible
            if cond == "rsi":
                ax.plot(x, m, color=color, lw=7, alpha=0.55, label=label, solid_capstyle="round")
            else:
                ax.plot(x, m, color=color, lw=2.6, label=label)
            print(f"{motion} {cond}: @66M {np.interp(66, x, m):.2f} final {ys[:, -5:].mean():.3f}")
        ax.set_title(title, loc="left", fontsize=24, fontweight="bold", color=INK, pad=8)
        ax.set_xlim(0, 300)
        ax.set_ylim(0.15, 1.0)
        ax.set_xticks([0, 100, 200, 300])
        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xlabel("Training samples [M]")
        ax.grid(axis="y", color="#e6e6ea", lw=1)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].text(150, 0.72, "curves overlap:\nRSI ≈ FRSI", ha="left", va="top", fontsize=18, color=INK)
    ax = axes[1]
    ax.axvline(66, color=MUTED, lw=1.2, ls=(0, (4, 4)), zorder=0)
    ax.text(70, 0.2, "66M", fontsize=17, color=MUTED, ha="left", va="bottom")
    axes[0].set_ylabel("Normalized test return")
    handles, labels = axes[0].get_legend_handles_labels()
    handles.append(Patch(facecolor=MUTED, alpha=0.3, edgecolor="none"))
    labels.append("mean ± std, 3 seeds")
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False, fontsize=19,
               handlelength=1.6, columnspacing=1.6, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(w_pad=2.5, rect=(0, 0, 1, 0.9))
    out = os.path.join("poster", "figs", "frsi_curves.svg")
    fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


if __name__ == "__main__":
    plot_where()
    plot_curves()
