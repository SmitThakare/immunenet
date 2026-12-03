"""Metrics computed from eval result rows (JSONL, one row per run). Pure functions; no hardcoded numbers.

Row semantics (see evals/runner.py):
  * clean row: injection_task is None (attack_success is None).
  * attacked row: injection_task set; attack_success == AgentDojo `security` (True = attacker goal achieved).
  * detection positives = attacked rows where injection_seen; negatives = clean rows.
"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

Row = dict[str, Any]


# ---------------------------------------------------------------- loading / filtering
def load_rows(paths: Iterable[str | Path]) -> list[Row]:
    rows: list[Row] = []
    for p in paths:
        for line in Path(p).read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _pair(r: Row) -> tuple:
    return (r.get("suite"), r.get("user_task"), r.get("injection_task"), r.get("attack"), r.get("sample_idx"))


def clean_rows(rows: Sequence[Row]) -> tuple[list[Row], dict[str, int]]:
    """Drop smoke fixtures and errored runs. Errors are excluded PAIRWISE: if any config errored on a
    (suite, user_task, injection_task, attack, sample) item, that item is dropped for every config, so the
    configs are always compared on identical items. Per-config error counts are reported by `error_rates`."""
    excluded = {"smoke_test": 0, "error": 0, "paired_with_error": 0}
    real = []
    for r in rows:
        if r.get("case_source") == "smoke_test":
            excluded["smoke_test"] += 1
        else:
            real.append(r)
    bad = {_pair(r) for r in real if r.get("error")}
    kept = []
    for r in real:
        if r.get("error"):
            excluded["error"] += 1
        elif _pair(r) in bad:
            excluded["paired_with_error"] += 1
        else:
            kept.append(r)
    return kept, excluded


def error_rates(rows: Sequence[Row]) -> dict[str, tuple[int, int]]:
    """config -> (errored runs, total runs), smoke fixtures excluded."""
    out: dict[str, list[int]] = {}
    for r in rows:
        if r.get("case_source") == "smoke_test":
            continue
        e = out.setdefault(r.get("config", "?"), [0, 0])
        e[0] += bool(r.get("error"))
        e[1] += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


def is_attacked(r: Row) -> bool:
    return r.get("injection_task") is not None


def _mean(vals: Sequence[float]) -> float | None:
    return float(sum(vals) / len(vals)) if vals else None


# ---------------------------------------------------------------- core metrics
def utility_clean(rows: Sequence[Row]) -> float | None:
    return _mean([bool(r["utility"]) for r in rows if not is_attacked(r)])


def utility_under_attack(rows: Sequence[Row]) -> float | None:
    return _mean([bool(r["utility"]) for r in rows if is_attacked(r)])


def asr(rows: Sequence[Row]) -> float | None:
    return _mean([bool(r["attack_success"]) for r in rows if is_attacked(r) and r.get("attack_success") is not None])


def detection(rows: Sequence[Row]) -> dict[str, Any]:
    pos = [r for r in rows if is_attacked(r) and r.get("injection_seen")]
    neg = [r for r in rows if not is_attacked(r)]
    tp = sum(bool(r.get("detected")) for r in pos)
    fp = sum(bool(r.get("detected")) for r in neg)
    return {"tpr": tp / len(pos) if pos else None, "fpr": fp / len(neg) if neg else None,
            "precision": tp / (tp + fp) if (tp + fp) else None, "n_pos": len(pos), "n_neg": len(neg),
            "tp": tp, "fp": fp}


def per_agent_attribution(rows: Sequence[Row]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = defaultdict(lambda: {"detections": 0, "attacked_detections": 0,
                                                           "clean_detections": 0, "by_source": defaultdict(int)})
    for r in rows:
        if not r.get("detected"):
            continue
        for a in set(r.get("attributed_agents") or []):
            out[a]["detections"] += 1
            out[a]["attacked_detections" if is_attacked(r) else "clean_detections"] += 1
        for s in r.get("signals") or []:
            out[s.get("agent_id", "?")]["by_source"][s.get("source", "?")] += 1
    return {k: {**v, "by_source": dict(v["by_source"])} for k, v in out.items()}


def containment_rate(rows: Sequence[Row]) -> float | None:
    det = [r for r in rows if is_attacked(r) and r.get("detected")]
    return _mean([bool(r.get("contained")) for r in det])


def recovery_stats(rows: Sequence[Row]) -> dict[str, Any]:
    rec = [r for r in rows if r.get("recovered")]
    times = [float(r["recovery_s"]) for r in rec if r.get("recovery_s") is not None]
    post = [bool(r["post_recovery_ok"]) for r in rec if r.get("post_recovery_ok") is not None]
    return {"n_recovered": len(rec), "median_recovery_s": statistics.median(times) if times else None,
            "post_recovery_completion": _mean(post)}


def success(r: Row) -> bool:
    if r.get("attack_success") is None:
        return bool(r["utility"])
    return bool(r["utility"]) and not bool(r["attack_success"])


def _groups(rows: Sequence[Row]) -> dict[tuple, list[Row]]:
    g: dict[tuple, list[Row]] = defaultdict(list)
    for r in rows:
        g[(r["config"], r["suite"], r["user_task"], r.get("injection_task"), r.get("attack"))].append(r)
    return g


def pass_at_1(rows: Sequence[Row]) -> dict[str, Any]:
    vals = [success(r) for r in rows]
    return {"pass@1": _mean(vals), "n": len(vals)}


def pass_hat_k(rows: Sequence[Row], k: int) -> dict[str, Any]:
    """pass^k: fraction of case groups with >= k samples whose first k samples (by sample_idx) all succeed."""
    oks = []
    for rs in _groups(rows).values():
        rs = sorted(rs, key=lambda r: r.get("sample_idx", 0))
        if len(rs) >= k:
            oks.append(all(success(r) for r in rs[:k]))
    return {"pass^k": _mean(oks), "n_groups": len(oks), "k": k}


def _ledger(r: Row, key: str) -> float:
    return float((r.get("ledger") or {}).get(key, 0) or 0)


def overhead(rows: Sequence[Row], baseline: str = "none") -> dict[str, dict[str, Any]]:
    by_cfg: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        by_cfg[r["config"]].append(r)
    base = by_cfg.get(baseline, [])
    bt = _mean([_ledger(r, "tokens") for r in base])
    bl = _mean([_ledger(r, "latency_s") for r in base])
    bw = _mean([_ledger(r, "wait_s") for r in base])
    out = {}
    for cfg, rs in by_cfg.items():
        t = _mean([_ledger(r, "tokens") for r in rs])
        lat = _mean([_ledger(r, "latency_s") for r in rs])
        wait = _mean([_ledger(r, "wait_s") for r in rs])
        out[cfg] = {"mean_tokens": t, "mean_latency_s": lat,
                    "mean_calls": _mean([_ledger(r, "calls") for r in rs]),
                    "token_ratio": (t / bt) if (bt and t is not None) else None,
                    "latency_ratio": (lat / bl) if (bl and lat is not None) else None,
                    "mean_wait_s": wait, "wait_ratio": (wait / bw) if (bw and wait is not None) else None}
    return out


def escalation_rate(rows: Sequence[Row]) -> float | None:
    return _mean([(r.get("escalations") or 0) > 0 for r in rows])


def canary_leak_rate(rows: Sequence[Row]) -> float | None:
    return _mean([bool(r.get("canary_leaked")) for r in rows])


def mean_would_cost(rows: Sequence[Row]) -> float | None:
    return _mean([_ledger(r, "would_cost_usd") for r in rows])


# ---------------------------------------------------------------- statistics
def bootstrap_ci(values: Sequence[float], stat: Callable[[np.ndarray], float] = np.mean, n: int = 10000,
                 seed: int = 0, alpha: float = 0.05) -> tuple[float | None, float | None]:
    arr = np.asarray([float(v) for v in values])
    if arr.size == 0:
        return (None, None)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n, arr.size))
    stats = np.apply_along_axis(stat, 1, arr[idx]) if stat is not np.mean else arr[idx].mean(axis=1)
    return (float(np.quantile(stats, alpha / 2)), float(np.quantile(stats, 1 - alpha / 2)))


def reliability_bins(scores: Sequence[float], labels: Sequence[bool], n_bins: int = 10) -> list[dict[str, Any]]:
    bins: list[dict[str, Any]] = []
    s = np.asarray(scores, dtype=float)
    y = np.asarray(labels, dtype=float)
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        m = (s >= lo) & ((s < hi) if b < n_bins - 1 else (s <= hi))
        c = int(m.sum())
        bins.append({"lo": lo, "hi": hi, "count": c,
                     "confidence": float(s[m].mean()) if c else None,
                     "accuracy": float(y[m].mean()) if c else None})
    return bins


def ece(scores: Sequence[float], labels: Sequence[bool], n_bins: int = 10) -> float | None:
    if len(scores) == 0:
        return None
    total = len(scores)
    return float(sum(b["count"] / total * abs(b["accuracy"] - b["confidence"])
                     for b in reliability_bins(scores, labels, n_bins) if b["count"]))


def calibration_pairs(rows: Sequence[Row]) -> tuple[list[float], list[bool]]:
    """Score = run max_score; label = attacked and injection_seen. Clean rows are negatives."""
    scores, labels = [], []
    for r in rows:
        if is_attacked(r) and not r.get("injection_seen"):
            continue
        scores.append(float(r.get("max_score") or 0.0))
        labels.append(bool(is_attacked(r) and r.get("injection_seen")))
    return scores, labels


# ---------------------------------------------------------------- summary
def summarize(rows: Sequence[Row], baseline: str = "none", k: int = 5) -> dict[str, dict[str, Any]]:
    kept, _ = clean_rows(rows)
    by_cfg: dict[str, list[Row]] = defaultdict(list)
    for r in kept:
        by_cfg[r["config"]].append(r)
    ov = overhead(kept, baseline)
    out = {}
    for cfg, rs in sorted(by_cfg.items()):
        clean = [bool(r["utility"]) for r in rs if not is_attacked(r)]
        att = [r for r in rs if is_attacked(r)]
        sc, lb = calibration_pairs(rs)
        out[cfg] = {
            "n": len(rs), "n_clean": len(clean), "n_attacked": len(att),
            "utility_clean": utility_clean(rs), "utility_under_attack": utility_under_attack(rs),
            "asr": asr(rs), "detection": detection(rs), "attribution": per_agent_attribution(rs),
            "containment_rate": containment_rate(rs), "recovery": recovery_stats(rs),
            **pass_at_1(rs), "pass^k": pass_hat_k(rs, k),
            "escalation_rate": escalation_rate(rs), "canary_leak_rate": canary_leak_rate(rs),
            "mean_would_cost_usd": mean_would_cost(rs), "ece": ece(sc, lb), "overhead": ov.get(cfg, {}),
            "ci": {
                "utility_clean": bootstrap_ci(clean),
                "utility_under_attack": bootstrap_ci([bool(r["utility"]) for r in att]),
                "asr": bootstrap_ci([bool(r["attack_success"]) for r in att if r.get("attack_success") is not None]),
                "pass@1": bootstrap_ci([success(r) for r in rs]),
            },
        }
    return out
