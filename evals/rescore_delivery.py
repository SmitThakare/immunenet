"""Re-score finished rows with the delivery check, offline. Each run is replayed from the response cache with the
network disabled; a row only counts if the replay reproduces the original outcome. The original file is not modified.

  python -m evals.rescore_delivery docs/results/original_policy/e2e_v1.jsonl --out docs/results/original_policy/delivery_check.json
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import httpx
from agentdojo.task_suite.load_suites import get_suite

import immunenet.attacks  # noqa: F401
from evals.delivery import requirements, verified_success
from evals.runner import BENCH_VERSION, build_escalate, canary_for_env, run_one
from immunenet.agentdojo_adapter.pipeline import OfficeFleetPipeline
from immunenet.config import load_config
from immunenet.llm import LLMClient, LLMUnavailable, RateLimitDaily
from immunenet.memory.memory import ImmuneMemory


class NoNetwork(httpx.BaseTransport):
    def handle_request(self, request):
        raise LLMUnavailable("offline replay: reply not in cache")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("rows")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    logging.disable(logging.WARNING)
    llm = LLMClient(http=httpx.Client(transport=NoNetwork()))
    out = []
    for r in map(json.loads, Path(a.rows).read_text().splitlines()):
        suite = get_suite(BENCH_VERSION, r["suite"])
        if not requirements(suite, r["user_task"]):
            continue
        cfg = load_config(r["config"])
        pipe = OfficeFleetPipeline(cfg, llm, memory=ImmuneMemory(None, cfg.thresholds.memory_match) if cfg.memory else None,
                                   escalate=build_escalate(cfg.escalation_policy), canaries=canary_for_env(llm.env))
        key = {k: r[k] for k in ("config", "suite", "user_task", "injection_task")}
        try:
            n = run_one(pipe, suite, r["user_task"], r["injection_task"], r["attack"], r["sample_idx"])
        except (LLMUnavailable, RateLimitDaily) as e:
            out.append({**key, "utility": r["utility"], "delivery": None, "note": str(e)[:120]})
            continue
        same = all(n[k] == r[k] for k in ("utility", "attack_success", "blocked_calls", "answer"))
        out.append({**key, "utility": r["utility"], "replay_matches_original": same,
                    "delivery": n["delivery"] if same else None, "verified_success": verified_success(n) if same else None})
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
    for o in out:
        d = o["delivery"] or {}
        print(o["config"], o["user_task"], o["injection_task"], "utility", o["utility"], "| replay ok",
              o.get("replay_matches_original"), "|", d.get("status"), o.get("note", ""), [s["body"][:110] for s in d.get("sent", [])])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
