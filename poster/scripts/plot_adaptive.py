"""Poster figures for section 3: "Adaptive starts: FRSI vs. RC".

1. figs/adaptive_curves.svg — normalized test return (start at t=0, no ET) vs. samples,
   uniform RSI vs. FRSI (Isaac Gym, ours) vs. RC (Newton, Jeremy), spinkick | sideflip,
   mean +/- std over 3 seeds.
2. figs/start_where.svg — sideflip: where training episodes start over training.
   Heatmap = FRSI start-bin probability relative to uniform (mean over 3 seeds);
   orange steps = RC start phase (mean over 3 seeds).

Run from the repo root:
    python poster/scripts/plot_adaptive.py
"""
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
from plot_rsi_results import load_runs, read_log, MOTION_LENGTHS  # noqa: E402

C_RSI = "#009a93"
C_RC = "#e07b00"
C_FRSI = "#5b2a86"
INK = "#1f1f24"
MUTED = "#8a8a92"
HORIZON = 300
RC_N = 10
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


def load_rc(motion):
    logs = []
    for path in sorted(glob.glob(os.path.join("poster", "data", "rc_newton", motion, "seed*", "log.txt"))):
        log = read_log(path)
        log["Normalized_Test_Return"] = log["Test_Return"] / HORIZON
        logs.append(log)
    return {f"seed{i}": l for i, l in enumerate(logs)}


def mean_std(seeds, key="Normalized_Test_Return", xmax=300):
    logs = list(seeds.values())
    n = min(len(l["Samples"]) for l in logs)
    x = logs[0]["Samples"][:n] / 1e6
    ys = np.stack([l[key][:n] for l in logs])
    keep = x <= xmax + 1
    return x[keep], ys[:, keep]


def style_axes(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e6e6ea", lw=1)


# Direct-label placement: cond -> (x, dy, ha, va)
LABELS = {
    "spinkick": {"frsi": (160, 0.04, "center", "bottom"), "rsi": None, "rc": (95, -0.08, "left", "top")},
    "sideflip": {"frsi": (60, 0.06, "right", "bottom"), "rsi": (180, 0.05, "center", "bottom"),
                 "rc": (150, -0.08, "left", "top")},
}


def plot_curves():
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 112 * MM), sharey=True)
    for ax, motion, title in zip(axes, ["spinkick", "sideflip"], ["Spinkick", "Sideflip"]):
        runs = load_runs(os.path.join("poster", "data", "isaacgym", motion), HORIZON)
        series = [
            ("rsi", "RSI", C_RSI, runs["rsi"], "-"),
            ("frsi", "FRSI", C_FRSI, runs["frsi"], "-"),
            ("rc", "RC*", C_RC, load_rc(motion), (0, (5, 2.5))),
        ]
        for key, label, color, seeds, ls in series:
            x, ys = mean_std(seeds)
            m, s = ys.mean(0), ys.std(0)
            ax.fill_between(x, m - s, m + s, color=color, alpha=0.15, lw=0)
            ax.plot(x, m, color=color, lw=3.2, ls=ls)
            pos = LABELS[motion].get(key)
            if pos:
                lx, dy, ha, va = pos
                if motion == "spinkick" and key == "frsi":
                    label = "RSI ≈ FRSI"
                ax.text(lx, np.interp(lx, x, m) + dy, label, ha=ha, va=va,
                        fontsize=22, fontweight="bold", color=INK)
            to06 = [x[np.argmax(y >= 0.6)] if (y >= 0.6).any() else np.nan for y in ys]
            print(f"{motion} {key}: @66M {np.interp(66, x, m):.2f}, to0.6 {np.nanmean(to06):.0f}M, "
                  f"final {ys[:, -5:].mean():.3f}")
        ax.set_title(title, loc="left", fontsize=26, fontweight="bold", color=INK, pad=10)
        ax.set_xlim(0, 300)
        ax.set_ylim(0.0, 1.0)
        ax.set_xticks([0, 100, 200, 300])
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xlabel("Training samples [M]")
        style_axes(ax)
    # sideflip @ 66M: FRSI vs RSI
    ax = axes[1]
    ax.axvline(66, color=MUTED, lw=1, ls=(0, (4, 4)), zorder=0)
    ax.text(68, 0.05, "66M", fontsize=18, color=MUTED, ha="left", va="bottom")
    axes[0].set_ylabel("Normalized test return")
    fig.tight_layout(w_pad=2.5)
    out = os.path.join("poster", "figs", "adaptive_curves.svg")
    fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


def plot_start_where(motion="sideflip"):
    T = MOTION_LENGTHS[motion]
    runs = load_runs(os.path.join("poster", "data", "isaacgym", motion), HORIZON)
    probs = []
    for log in runs["frsi"].values():
        cols = sorted(k for k in log if k.startswith("Rsi_Prob_"))
        probs.append(np.stack([log[k] for k in cols]))  # [K, n]
    n = min(p.shape[1] for p in probs)
    P = np.mean([p[:, :n] for p in probs], axis=0)
    K = P.shape[0]
    rel = P * K
    x = list(runs["frsi"].values())[0]["Samples"][:n] / 1e6
    dx = np.diff(x).mean()
    xe = np.concatenate([[x[0] - dx / 2], (x[1:] + x[:-1]) / 2, [x[-1] + dx / 2]])
    xe = np.clip(xe, 0, None)
    ye = np.linspace(0, T, K + 1)

    cmap = LinearSegmentedColormap.from_list("v", ["#ffffff", "#e9e1f2", "#b79ad6", C_FRSI, "#2e1048"])
    fig, ax = plt.subplots(figsize=(262 * MM, 110 * MM))
    mesh = ax.pcolormesh(xe, ye, rel, cmap=cmap, vmin=0.5, vmax=2.5, shading="flat", rasterized=True)

    # RC start phase (mean over seeds), Newton runs
    rc = load_rc(motion)
    xr, stages = mean_std(rc, key="Rc_Stage")
    phase = (RC_N - 1 - stages) / RC_N * T
    ax.step(xr, phase.mean(0), where="post", color=C_RC, lw=4, ls=(0, (5, 2.5)))
    ax.text(xr[3] + 6, phase.mean(0)[3] + 0.05, "RC start", color=INK, fontsize=20,
            fontweight="bold", ha="left", va="bottom")
    ax.text(200, 1.62, "FRSI: hard phases\nstill over-sampled", color=INK, fontsize=20,
            fontweight="bold", ha="center", va="bottom")

    ax.set_xlim(0, 300)
    ax.set_ylim(0, T)
    ax.set_xticks([0, 100, 200, 300])
    ax.set_xlabel("Training samples [M]")
    ax.set_ylabel("Start $t_0$ in clip [s]")
    ax.set_title("Sideflip: where training episodes start", loc="left", fontsize=26,
                 fontweight="bold", color=INK, pad=10)
    ax.spines[["top", "right"]].set_visible(False)
    cb = fig.colorbar(mesh, ax=ax, pad=0.02, aspect=12, ticks=[0.5, 1, 1.5, 2, 2.5])
    cb.set_label("FRSI start prob. (× uniform)", fontsize=18)
    cb.ax.tick_params(labelsize=18)
    cb.outline.set_visible(False)
    fig.tight_layout()
    out = os.path.join("poster", "figs", "start_where.svg")
    fig.savefig(out, transparent=True, dpi=200, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


if __name__ == "__main__":
    plot_curves()
    plot_start_where()
