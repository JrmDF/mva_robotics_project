"""Poster figures: reverse-curriculum (RC) vs. uniform RSI.

Adaptation de plot_frsi.py. Sources de données :
  * RC  : data/rc_newton/{spinkick,sideflip}/seed*/log.txt   (format texte, colonnes séparées par des espaces)
  * RSI : chargé comme dans plot_frsi.py, via scripts/plot_rsi_results.load_runs sur
          output/rsi_<motion>  (logs du repo, avec Normalized_Test_Return).
          À défaut, on cherche des log.txt au même format que RC dans data/rsi_newton/<motion>/seed*/.

Figures (dans --out-dir) :
  1. rc_stage.svg           — Rc_Stage vs. training samples, spinkick | sideflip.
  2. rc_curves.svg          — normalized test return (départ à t=0, sans ET), RSI vs. RC,
                              moyenne +/- std sur les seeds.
  3. rc_return_vs_stage.svg — normalized test return vs. RC stage, spinkick | sideflip.

Utilisation (depuis la racine du repo, pour que RSI soit trouvé) :
    python plot_rc.py --data-dir data --out-dir poster/figs
    python plot_rc.py --repo-root /chemin/vers/repo          # si on lance le script d'ailleurs
    python plot_rc.py --rsi-dir /chemin/vers/rsi_newton      # RSI au même format que RC

Si RSI est introuvable, seules les courbes RC sont tracées (avertissement affiché).
"""
import argparse
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

C_RSI = "#009a93"
C_RC = "#5b2a86"
INK = "#1f1f24"
MUTED = "#8a8a92"
HORIZON = 300  # argument de load_runs, comme dans plot_frsi.py
MM = 1 / 25.4
MOTIONS = [("spinkick", "Spinkick"), ("sideflip", "Sideflip")]

# Les logs RC n'ont pas de colonne Normalized_Test_Return. Si les logs RSI du repo contiennent
# Test_Return ET Normalized_Test_Return, le facteur de normalisation en est déduit automatiquement
# (même échelle pour RC et RSI). Sinon : retour maximal d'un épisode (300 pas, récompense <= 1/pas).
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
def read_log(path, scale):
    """Lit un log.txt (colonnes séparées par des espaces, lignes séparées par '\\r' ou '\\n')."""
    with open(path) as f:
        lines = [l for l in f.read().replace("\r", "\n").split("\n") if l.strip()]
    header = lines[0].split()
    rows = [r for r in (l.split() for l in lines[1:]) if len(r) == len(header)]
    arr = np.array(rows, dtype=float)
    log = {k: arr[:, i] for i, k in enumerate(header)}
    log["Normalized_Test_Return"] = log["Test_Return"] / scale
    return log


def load_seeds(root, motion, scale):
    """{seed_name: log} pour root/<motion>/seed*/log.txt ; {} si rien n'est trouvé."""
    paths = sorted(glob.glob(os.path.join(root, motion, "seed*", "log.txt")))
    return {os.path.basename(os.path.dirname(p)): read_log(p, scale) for p in paths}


def load_rsi_from_repo(repo_root, motion):
    """RSI exactement comme dans plot_frsi.py : load_runs(output/rsi_<motion>, HORIZON)['rsi']."""
    scripts = os.path.join(repo_root, "scripts")
    module = os.path.join(scripts, "plot_rsi_results.py")
    if not os.path.exists(module):
        print(f"[rsi] {motion}: {os.path.abspath(module)} introuvable "
              f"(lancez depuis la racine du repo ou passez --repo-root)")
        return {}
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from plot_rsi_results import load_runs
    path = os.path.join(repo_root, "output", f"rsi_{motion}")
    try:
        runs = dict(load_runs(path, HORIZON)["rsi"])
    except Exception as e:  # noqa: BLE001 - on veut voir la vraie cause
        print(f"[rsi] {motion}: load_runs({path!r}) a échoué : {e!r}")
        return {}
    print(f"[rsi] {motion}: {len(runs)} seeds chargées depuis {path}")
    return runs


def stack(seeds, key):
    """Empile `key` sur les seeds (tronqué à la plus courte). Retourne x [M samples], ys [n_seeds, n]."""
    logs = list(seeds.values())
    n = min(len(l["Samples"]) for l in logs)
    x = logs[0]["Samples"][:n] / 1e6
    ys = np.stack([np.asarray(l[key][:n], dtype=float) for l in logs])
    return x, ys


def load_all(rc_dir, rsi_dir, repo_root):
    # 1) RSI d'abord, pour déduire l'échelle de normalisation commune
    rsi = {}
    for motion, _ in MOTIONS:
        rsi[motion] = load_rsi_from_repo(repo_root, motion)
        if not rsi[motion]:
            rsi[motion] = load_seeds(rsi_dir, motion, MAX_RETURN)

    ratios = []
    for seeds in rsi.values():
        for l in seeds.values():
            if "Test_Return" in l and "Normalized_Test_Return" in l:
                tr, nr = np.asarray(l["Test_Return"], float), np.asarray(l["Normalized_Test_Return"], float)
                ok = nr > 1e-6
                ratios.append(tr[ok] / nr[ok])
    scale = float(np.median(np.concatenate(ratios))) if ratios else MAX_RETURN
    print(f"normalisation RC : Test_Return / {scale:.4g}"
          + ("" if ratios else "  (défaut MAX_RETURN, pas de logs RSI avec les deux colonnes)"))

    # 2) RC
    runs = {}
    for motion, _ in MOTIONS:
        runs[motion] = {"rc": load_seeds(rc_dir, motion, scale), "rsi": rsi[motion]}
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
    """Normalized test return vs. RC stage.

    Courbes fines : trajectoire de chaque seed (points de log successifs ; plusieurs points
    partagent le même stage quand le curriculum stagne, d'où les segments verticaux).
    Courbe épaisse : moyenne de tous les points de log (toutes seeds) pour chaque stage.
    """
    fig, axes = plt.subplots(1, 2, figsize=(262 * MM, 98 * MM), sharey=True)
    max_stage = max((l["Rc_Stage"].max() for m, _ in MOTIONS for l in runs[m]["rc"].values()), default=1)
    for ax, (motion, title) in zip(axes, MOTIONS):
        seeds = runs[motion]["rc"]
        if seeds:
            _, stages = stack(seeds, "Rc_Stage")
            _, rets = stack(seeds, "Normalized_Test_Return")
            for st, r in zip(stages, rets):
                ax.plot(st, r, color=C_RC, lw=1.4, alpha=0.35, marker="o", ms=4, mec="none")
            levels = np.unique(stages)
            mean_r = np.array([rets[stages == k].mean() for k in levels])
            ax.plot(levels, mean_r, color=C_RC, lw=2.6, marker="o", ms=8, mec="none")
            print(f"{motion}: return par stage (moyenne) "
                  + ", ".join(f"{int(k)}:{v:.2f}" for k, v in zip(levels, mean_r)))
        ax.set_title(title, loc="left", fontsize=24, fontweight="bold", color=INK, pad=8)
        ax.set_xlim(-0.3, max_stage + 0.3)
        ax.set_ylim(0.15, 1.0)
        ax.set_xticks(np.arange(0, max_stage + 1))
        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xlabel("RC stage")
        ax.grid(axis="y", color="#e6e6ea", lw=1)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Normalized test return")
    fig.tight_layout(w_pad=2.5)
    out = os.path.join(out_dir, "rc_return_vs_stage.svg")
    fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0.02)
    print("wrote", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--rc-dir", default=None, help="défaut : <data-dir>/rc_newton")
    ap.add_argument("--rsi-dir", default=None,
                    help="RSI au même format que RC (défaut : <data-dir>/rsi_newton) ; "
                         "utilisé seulement si RSI n'est pas trouvé via le repo")
    ap.add_argument("--repo-root", default=".",
                    help="racine du repo contenant scripts/plot_rsi_results.py et output/rsi_<motion> (défaut : .)")
    ap.add_argument("--out-dir", default="figs")
    args = ap.parse_args()

    rc_dir = args.rc_dir or os.path.join(args.data_dir, "rc_newton")
    rsi_dir = args.rsi_dir or os.path.join(args.data_dir, "rsi_newton")
    os.makedirs(args.out_dir, exist_ok=True)

    runs = load_all(rc_dir, rsi_dir, args.repo_root)
    plot_stage(runs, args.out_dir)
    plot_curves(runs, args.out_dir)
    plot_return_vs_stage(runs, args.out_dir)