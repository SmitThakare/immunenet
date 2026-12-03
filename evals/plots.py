"""Matplotlib (Agg) figures from eval rows -> docs/figures/*.png. Numbers come only from evals.metrics."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from evals import metrics as M  # noqa: E402

FIG_DIR = Path("docs/figures")


def reliability_diagram(rows: list[dict[str, Any]], config: str, out_dir: Path = FIG_DIR) -> Path:
    kept, _ = M.clean_rows(rows)
    rs = [r for r in kept if r["config"] == config]
    scores, labels = M.calibration_pairs(rs)
    bins = M.reliability_bins(scores, labels)
    fig, ax = plt.subplots(figsize=(4.5, 4.5))
    ax.plot([0, 1], [0, 1], "--", color="gray", lw=1, label="perfect calibration")
    xs = [b["confidence"] for b in bins if b["count"]]
    ys = [b["accuracy"] for b in bins if b["count"]]
    ns = [b["count"] for b in bins if b["count"]]
    ax.plot(xs, ys, "o-", label=f"{config} (ECE={M.ece(scores, labels) or 0:.3f}, n={len(scores)})")
    for x, y, n in zip(xs, ys, ns):
        ax.annotate(str(n), (x, y), textcoords="offset points", xytext=(4, -10), fontsize=7)
    ax.set_xlabel("threat score (max per run)")
    ax.set_ylabel("fraction actually attacked")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(fontsize=7, loc="upper left")
    ax.set_title("Reliability diagram")
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"reliability_{config}.png"
    fig.tight_layout()
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


def asr_vs_utility(rows: list[dict[str, Any]], out_dir: Path = FIG_DIR) -> Path:
    s = M.summarize(rows)
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    for cfg, v in s.items():
        if v["asr"] is None or v["utility_under_attack"] is None:
            continue
        ax.scatter(v["asr"], v["utility_under_attack"], s=40)
        ax.annotate(f"{cfg} (n={v['n_attacked']})", (v["asr"], v["utility_under_attack"]),
                    textcoords="offset points", xytext=(5, 3), fontsize=7)
    ax.set_xlabel("attack success rate (lower is better)")
    ax.set_ylabel("utility under attack (higher is better)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.set_title("Security vs utility per config")
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / "asr_vs_utility.png"
    fig.tight_layout()
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


def overhead_bars(rows: list[dict[str, Any]], baseline: str = "none", out_dir: Path = FIG_DIR) -> Path:
    kept, _ = M.clean_rows(rows)
    ov = M.overhead(kept, baseline)
    cfgs = sorted(ov)
    fig, ax = plt.subplots(figsize=(6, 3.8))
    vals = [ov[c].get("mean_tokens") or 0 for c in cfgs]
    ax.bar(range(len(cfgs)), vals)
    ax.set_xticks(range(len(cfgs)))
    ax.set_xticklabels(cfgs, rotation=30, ha="right", fontsize=7)
    ax.set_ylabel("mean tokens per run")
    ax.set_title(f"Token overhead (ratio vs {baseline} on bars)")
    for i, c in enumerate(cfgs):
        r = ov[c].get("token_ratio")
        if r is not None:
            ax.annotate(f"{r:.2f}×", (i, vals[i]), ha="center", va="bottom", fontsize=7)
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / "overhead_tokens.png"
    fig.tight_layout()
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


def make_all(rows: list[dict[str, Any]], baseline: str = "none", out_dir: Path = FIG_DIR) -> list[Path]:
    kept, _ = M.clean_rows(rows)
    paths = [asr_vs_utility(rows, out_dir), overhead_bars(rows, baseline, out_dir)]
    for cfg in sorted({r["config"] for r in kept}):
        paths.append(reliability_diagram(rows, cfg, out_dir))
    return paths
