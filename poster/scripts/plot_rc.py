"""Poster figures: reverse-curriculum (RC) vs. uniform RSI.

Sources de données (format texte, colonnes séparées par des espaces) :
  * RC  : <data-dir>/rc_newton/{spinkick,sideflip}/seed*/log.txt
  * RSI : <data-dir>/isaacgym/{spinkick,sideflip}/rsi/seed*/log.txt
          (ou <data-dir>/rsi_newton/{spinkick,sideflip}/seed*/log.txt)

Figures (dans --out-dir) :
  1. rc_stage.svg           — Rc_Stage vs. training samples, spinkick | sideflip.
  2. rc_curves.svg          — normalized test return (départ à t=0, sans ET), RSI vs. RC,
                              moyenne +/- std sur les seeds.
  3. rc_return_vs_stage.svg — normalized test return vs. RC stage, avec colormap indiquant
                              le nombre moyen de samples vus par stage (sur les seeds).

Utilisation :
    python poster/scripts/plot_rc.py --data-dir poster/data --out-dir poster/figs
"""
import argparse
import glob
import os

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap, Normalize
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

C_RSI = "#009a93"
C_RC = "#d95f02"
INK = "#1f1f24"
MUTED = "#8a8a92"
MM = 1 / 25.4
MOTIONS = [("spinkick", "Spinkick"), ("sideflip", "Sideflip")]

# Retour maximal d'un épisode (300 pas, récompense <= 1/pas).
MAX_RETURN = 300.0
REF_M = 66  # trait vertical de référence [M samples] ; None pour le désactiver

_installed = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((f for f in ["Helvetica Neue", "Helvetica", "Arial"] if f in _installed), "DejaVu Sans")

plt.rcParams.update({
    "font.family": [FONT],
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


# --------------------------------------------------------------------------- data loading
def read_log(path, scale=MAX_RETURN):
    """Lit un log.txt (colonnes séparées par des espaces, lignes séparées par '\\r' ou '\\n')."""
    with open(path) as f:
        lines = [l for l in f.read().replace("\r", "\n").split("\n") if l.strip()]
    header = lines[0].split()
    rows = [r for r in (l.split() for l in lines[1:]) if len(r) == len(header)]
    arr = np.array(rows, dtype=float)
    log = {k: arr[:, i] for i, k in enumerate(header)}
    log["Normalized_Test_Return"] = log["Test_Return"] / scale
    return log


def load_seeds(root, motion, scale=MAX_RETURN):
    """{seed_name: log} pour root/<motion>[/rsi]/seed*/log.txt ; {} si rien n'est trouvé."""
    for pattern in (
        os.path.join(root, motion, "seed*", "log.txt"),
        os.path.join(root, motion, "rsi", "seed*", "log.txt"),
    ):
        paths = sorted(glob.glob(pattern))
        if paths:
            return {os.path.basename(os.path.dirname(p)): read_log(p, scale) for p in paths}
    return {}


def stack(seeds, key):
    """Empile `key` sur les seeds (tronqué à la plus courte). Retourne x [M samples], ys [n_seeds, n]."""
    logs = list(seeds.values())
    n = min(len(l["Samples"]) for l in logs)
    x = logs[0]["Samples"][:n] / 1e6
    ys = np.stack([np.asarray(l[key][:n], dtype=float) for l in logs])
    return x, ys


def load_all(rc_dir, rsi_dir):
    runs = {}
    for motion, _ in MOTIONS:
        runs[motion] = {
            "rc": load_seeds(rc_dir, motion, MAX_RETURN),
            "rsi": load_seeds(rsi_dir, motion, MAX_RETURN),
        }
        for cond in ("rc", "rsi"):
            if not runs[motion][cond]:
                print(f"[warn] aucun log pour {cond} / {motion}")
    return runs


# --------------------------------------------------------------------------- figure 1
def plot_stage(runs, out_dir):
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 86 * MM), sharey=True)
    max_stage = max((l["Rc_Stage"].max() for m, _ in MOTIONS for l in runs[m]["rc"].values()), default=1)
    for ax, (motion, title) in zip(axes, MOTIONS):
        seeds = runs[motion]["rc"]
        if seeds:
            x, ys = stack(seeds, "Rc_Stage")
            for y in ys:
                ax.step(x, y, where="post", color=C_RC, lw=1.4, alpha=0.35)
            ax.step(x, ys.mean(0), where="post", color=C_RC, lw=2.6)
            print(f"{motion} RC stage: final {ys[:, -1].tolist()}")
        ax.set_xlim(0, 300)
        ax.set_ylim(-0.3, max_stage + 0.5)
        ax.set_xticks([0, 100, 200, 300])
        ax.set_yticks(np.arange(0, max_stage + 1, 2))
        ax.set_xlabel("Training samples [M]")
        ax.set_title(title, loc="left", fontsize=24, fontweight="bold", color=INK, pad=8)
        ax.grid(axis="y", color="#e6e6ea", lw=1)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("RC stage")
    fig.tight_layout(w_pad=1.5)
    out = os.path.join(out_dir, "rc_stage.svg")
    fig.savefig(out, transparent=True, dpi=200, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


# --------------------------------------------------------------------------- figure 2
def plot_curves(runs, out_dir):
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 98 * MM), sharey=True)
    n_seeds = 0
    for ax, (motion, title) in zip(axes, MOTIONS):
        for cond, color, label in [("rsi", C_RSI, "RSI (uniform start)"), ("rc", C_RC, "RC")]:
            seeds = runs[motion][cond]
            if not seeds:
                continue
            x, ys = stack(seeds, "Normalized_Test_Return")
            n_seeds = max(n_seeds, len(seeds))
            m, s = ys.mean(0), ys.std(0)
            ax.fill_between(x, m - s, m + s, color=color, alpha=0.16, lw=0)
            # RSI dessiné large en dessous, RC fin au-dessus, pour que les courbes qui
            # se chevauchent restent visibles
            if cond == "rsi":
                ax.plot(x, m, color=color, lw=7, alpha=0.55, label=label, solid_capstyle="round")
            else:
                ax.plot(x, m, color=color, lw=2.6, label=label)
            final = ys[:, x >= 0.9 * x[-1]].mean()
            print(f"{motion} {cond}: @{REF_M}M {np.interp(REF_M, x, m):.2f} final {final:.3f}")
        ax.set_title(title, loc="left", fontsize=24, fontweight="bold", color=INK, pad=8)
        ax.set_xlim(0, 300)
        ax.set_ylim(0.15, 1.0)
        ax.set_xticks([0, 100, 200, 300])
        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xlabel("Training samples [M]")
        ax.grid(axis="y", color="#e6e6ea", lw=1)
        ax.spines[["top", "right"]].set_visible(False)
    if REF_M is not None:
        ax = axes[1]
        ax.axvline(REF_M, color=MUTED, lw=1.2, ls=(0, (4, 4)), zorder=0)
        ax.text(REF_M + 4, 0.2, f"{REF_M}M", fontsize=17, color=MUTED, ha="left", va="bottom")
    axes[0].set_ylabel("Normalized test return")
    handles, labels = axes[0].get_legend_handles_labels()
    handles.append(Patch(facecolor=MUTED, alpha=0.3, edgecolor="none"))
    labels.append(f"mean ± std, {n_seeds} seeds")
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False, fontsize=19,
               handlelength=1.6, columnspacing=1.6, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(w_pad=2.5, rect=(0, 0, 1, 0.9))
    out = os.path.join(out_dir, "rc_curves.svg")
    fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


# --------------------------------------------------------------------------- figure 3
def plot_return_vs_stage(runs, out_dir):
    """Normalized test return vs. RC stage avec colormap des samples vus par stage.

    Courbes fines : trajectoire de chaque seed (points de log successifs ; plusieurs points
    partagent le même stage quand le curriculum stagne, d'où les segments verticaux).
    Points colorés : moyenne du return pour chaque stage, colorée selon le nombre moyen
    de samples [M] passés dans ce stage sur les seeds.
    """
    cmap = LinearSegmentedColormap.from_list("rc_samples", ["#fbd9bd", "#f4a261", C_RC, "#7a2e00"])
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 98 * MM), sharey=True)
    max_stage = max((l["Rc_Stage"].max() for m, _ in MOTIONS for l in runs[m]["rc"].values()), default=1)

    stats = {}
    for motion, _ in MOTIONS:
        seeds = runs[motion]["rc"]
        if not seeds:
            continue
        x, stages = stack(seeds, "Rc_Stage")
        _, rets = stack(seeds, "Normalized_Test_Return")
        stages_int = np.rint(stages).astype(int)
        dx = np.diff(x, prepend=0.0)
        levels = np.unique(stages_int)
        mean_r = np.array([rets[stages_int == k].mean() for k in levels])
        mean_samples = np.array([
            sum(dx[st == k].sum() for st in stages_int) / len(seeds) for k in levels
        ])
        stats[motion] = (stages, rets, levels, mean_r, mean_samples)

    vmax = max((s[4].max() for s in stats.values()), default=1.0)
    norm = Normalize(vmin=0.0, vmax=vmax)
    sc = None

    for ax, (motion, title) in zip(axes, MOTIONS):
        if motion in stats:
            stages, rets, levels, mean_r, mean_samples = stats[motion]
            for st, r in zip(stages, rets):
                ax.plot(st, r, color=C_RC, lw=1.3, alpha=0.25, marker="o", ms=3.5, mec="none", zorder=1)
            ax.plot(levels, mean_r, color=INK, lw=2.0, alpha=0.45, zorder=2)
            sc = ax.scatter(
                levels, mean_r, c=mean_samples, cmap=cmap, norm=norm,
                s=130, edgecolors=INK, linewidths=1.0, zorder=3,
            )
            print(f"{motion}: return (samples) par stage "
                  + ", ".join(f"{int(k)}:{v:.2f} ({ms:.1f}M)"
                              for k, v, ms in zip(levels, mean_r, mean_samples)))
        ax.set_title(title, loc="left", fontsize=24, fontweight="bold", color=INK, pad=8)
        ax.set_xlim(-0.3, max_stage + 0.3)
        ax.set_ylim(0.15, 1.0)
        ax.set_xticks(np.arange(0, max_stage + 1))
        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xlabel("RC stage")
        ax.grid(axis="y", color="#e6e6ea", lw=1)
        ax.spines[["top", "right"]].set_visible(False)

    axes[0].set_ylabel("Normalized test return")
    fig.tight_layout(w_pad=2.0, rect=(0, 0, 0.9, 1))
    if sc is not None:
        cax = fig.add_axes([0.915, 0.22, 0.018, 0.66])
        cb = fig.colorbar(sc, cax=cax)
        cb.set_label("Mean samples per stage [M]", fontsize=17)
        cb.ax.tick_params(labelsize=16)
        cb.outline.set_visible(False)
    out = os.path.join(out_dir, "rc_return_vs_stage.svg")
    fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--rc-dir", default=None, help="défaut : <data-dir>/rc_newton")
    ap.add_argument("--rsi-dir", default=None, help="défaut : <data-dir>/isaacgym (ou <data-dir>/rsi_newton)")
    ap.add_argument("--out-dir", default="figs")
    args = ap.parse_args()

    rc_dir = args.rc_dir or os.path.join(args.data_dir, "rc_newton")
    rsi_dir = args.rsi_dir or next(
        (os.path.join(args.data_dir, d) for d in ("isaacgym", "rsi_newton")
         if os.path.isdir(os.path.join(args.data_dir, d))),
        os.path.join(args.data_dir, "isaacgym"),
    )
    os.makedirs(args.out_dir, exist_ok=True)

    runs = load_all(rc_dir, rsi_dir)
    plot_stage(runs, args.out_dir)
    plot_curves(runs, args.out_dir)
    plot_return_vs_stage(runs, args.out_dir)