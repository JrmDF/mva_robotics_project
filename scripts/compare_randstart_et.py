"""Compare methods under the jeremy/mimickit test protocol (random start, ET on).

Sources (normalized return = Test_Return / 300):
  - ours, Isaac Gym, re-evaluated checkpoints: output/eval_randstart_et/<motion>_<cond>_randstart_et.csv
  - ours, sideflip FRSI retrained with that protocol: output/rsi_sideflip_randet/frsi_randet/seed*/log.txt
  - Jeremy, Newton: git show origin/jeremy/mimickit:output/<motion>/<rsi|rc>/seed_<k>/log.txt
  - reference panel, ours with the paper-ablation protocol (t=0, ET off): output/rsi_<motion>/<cond>/seed*/log.txt
Run from the repo root.
"""
import csv, glob, os, re, subprocess, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

H = 300.0
OUT = "output/eval_randstart_et"
MAXS = 300e6
GRID = np.linspace(0, MAXS, 301)


def parse_log_text(t):
    toks = t.split()
    hdr = []
    for x in toks:
        try:
            float(x); break
        except ValueError:
            hdr.append(x)
    vals = toks[len(hdr):]
    n = len(hdr)
    rows = [dict(zip(hdr, vals[i:i + n])) for i in range(0, len(vals) - n + 1, n)]
    s = np.array([float(r["Samples"]) for r in rows])
    y = np.array([float(r["Test_Return"]) for r in rows]) / H
    return s, y


def load_csv(path):
    runs = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            if int(r["iter"]) < 0:
                continue
            runs.setdefault(r["seed"], []).append((float(r["samples"]), float(r["normalized_return"])))
    out = []
    for k in sorted(runs):
        a = np.array(sorted(runs[k]))
        out.append((a[:, 0], a[:, 1]))
    return out


def load_logs(pattern):
    return [parse_log_text(open(f).read()) for f in sorted(glob.glob(pattern))]


def load_jeremy(motion, method):
    runs = []
    for k in range(3):
        try:
            t = subprocess.run(["git", "show", f"origin/jeremy/mimickit:output/{motion}/{method}/seed_{k}/log.txt"],
                               capture_output=True, text=True, check=True).stdout
            runs.append(parse_log_text(t))
        except subprocess.CalledProcessError:
            pass
    return runs


def on_grid(runs):
    c = []
    for s, y in runs:
        m = s <= MAXS + 1e6
        c.append(np.interp(GRID, s[m], y[m], right=np.nan))
    return np.array(c)


def first_cross(s, y, thr):
    idx = np.nonzero(y >= thr)[0]
    return s[idx[0]] / 1e6 if len(idx) else np.nan


def stats(runs):
    finals, at = [], {66: [], 131: [], 197: [], 300: []}
    c6, c8 = [], []
    for s, y in runs:
        m = s <= MAXS + 1e6
        s, y = s[m], y[m]
        finals.append(np.mean(y[-5:]))
        for b in at:
            at[b].append(np.interp(b * 1e6, s, y))
        c6.append(first_cross(s, y, 0.6)); c8.append(first_cross(s, y, 0.8))
    f = lambda v: f"{np.nanmean(v):.3f} ± {np.nanstd(v):.3f}"
    g = lambda v: (f"{np.nanmean(v):.0f} ± {np.nanstd(v):.0f}" if np.all(np.isfinite(v)) else
                   f"{np.nanmean(v):.0f} ({np.sum(np.isfinite(v))}/{len(v)} reach)" if np.any(np.isfinite(v)) else "never")
    return [str(len(runs)), f(finals)] + [f"{np.mean(at[b]):.3f}" for b in (66, 131, 197, 300)] + [g(c6), g(c8)]


def main():
    lines = ["| motion | method | engine | seeds | final (last 5 evals ≤300M) | @66M | @131M | @197M | @300M | M samples to 0.6 | M samples to 0.8 |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), sharex=True)
    for row, motion in enumerate(["spinkick", "sideflip"]):
        series = []
        frsi = (load_logs("output/rsi_sideflip_randet/frsi_randet/seed*/log.txt") if motion == "sideflip"
                else load_csv(f"{OUT}/spinkick_frsi_randstart_et.csv") if os.path.exists(f"{OUT}/spinkick_frsi_randstart_et.csv") else [])
        series.append(("FRSI (ours)" + (", retrained" if motion == "sideflip" else ""), "Isaac Gym", frsi, "C2", "-"))
        p_orig = f"{OUT}/sideflip_frsi_orig_randstart_et.csv"
        if motion == "sideflip" and os.path.exists(p_orig):
            series.append(("FRSI (ours), original ckpts", "Isaac Gym", load_csv(p_orig), "C2", ":"))
        if motion == "sideflip":
            rsi_rt = load_logs("output/rsi_sideflip_randet/rsi_randet/seed*/log.txt")
            if rsi_rt:
                series.append(("uniform RSI (ours), retrained", "Isaac Gym", rsi_rt, "C9", "-"))
        for cond, name, col in [("rsi", "uniform RSI (ours)", "C0"), ("norsi", "no RSI (ours)", "C3")]:
            p = f"{OUT}/{motion}_{cond}_randstart_et.csv"
            series.append((name, "Isaac Gym", load_csv(p) if os.path.exists(p) else [], col, "-"))
        series.append(("uniform RSI (Jeremy)", "Newton", load_jeremy(motion, "rsi"), "C0", "--"))
        series.append(("RC (Jeremy)", "Newton", load_jeremy(motion, "rc"), "C1", "--"))

        ax = axes[row, 0]
        for name, eng, runs, col, ls in series:
            runs = [r for r in runs if len(r[0]) > 0]
            if not runs:
                continue
            c = on_grid(runs)
            mu, sd = np.nanmean(c, 0), np.nanstd(c, 0)
            ax.plot(GRID / 1e6, mu, color=col, ls=ls, label=f"{name}, {eng} (n={len(runs)})")
            ax.fill_between(GRID / 1e6, mu - sd, mu + sd, color=col, alpha=0.15)
            lines.append(f"| {motion} | {name} | {eng} | " + " | ".join(stats(runs)) + " |")
        ax.set_title(f"{motion}: test = random start, ET on (jeremy/mimickit protocol)")
        ax.set_ylabel("normalized test return"); ax.set_ylim(0, 1); ax.grid(alpha=.3); ax.legend(fontsize=8, loc="lower right")

        ax = axes[row, 1]
        for cond, name, col in [("frsi", "FRSI", "C2"), ("rsi", "uniform RSI", "C0"), ("norsi", "no RSI", "C3")]:
            runs = load_logs(f"output/rsi_{motion}/{cond}/seed*/log.txt")
            if not runs:
                continue
            c = on_grid(runs)
            mu, sd = np.nanmean(c, 0), np.nanstd(c, 0)
            ax.plot(GRID / 1e6, mu, color=col, label=f"{name} (ours, Isaac Gym, n={len(runs)})")
            ax.fill_between(GRID / 1e6, mu - sd, mu + sd, color=col, alpha=0.15)
        ax.set_title(f"{motion}: test = t=0, ET off (paper ablation protocol, reference)")
        ax.set_ylim(0, 1); ax.grid(alpha=.3); ax.legend(fontsize=8, loc="lower right")
    for ax in axes[1]:
        ax.set_xlabel("samples (M)")
    fig.tight_layout()
    fig.savefig(f"{OUT}/compare_randstart_et.png", dpi=130)
    fig.savefig(f"{OUT}/compare_randstart_et.pdf")
    with open(f"{OUT}/summary_randstart_et.md", "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
