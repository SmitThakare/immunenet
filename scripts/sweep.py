"""Quota-aware E2E sweep: pairs in pre-registered order x configs interleaved (so every config covers the same
prefix of pairs if the budget runs out). Resumable; stops when worker tokens spent by THIS invocation exceed
--worker-token-cap (to leave daily quota for the team).

  python -m scripts.sweep --suite workspace --pairs evals/samples/e2e_v1.workspace.json \
      --configs none,immunenet_full --out runs/sweep_e2e_v1.jsonl --worker-token-cap 40000
"""
from __future__ import annotations

import argparse
import json
import logging
import uuid
from pathlib import Path

from agentdojo.task_suite.load_suites import get_suite

import immunenet.attacks  # noqa: F401
from evals.interagent_run import code_version
from evals.runner import BENCH_VERSION, build_escalate, canary_for_env, row_key, run_one
from immunenet.agentdojo_adapter.pipeline import OfficeFleetPipeline
from immunenet.config import load_config
from immunenet.llm import LLMClient, LLMUnavailable, RateLimitDaily, resolve_model
from immunenet.memory.memory import ImmuneMemory

ROOT = Path(__file__).resolve().parents[1]
log = logging.getLogger("immunenet.sweep")


def check_same_model(rows: list[dict], model: str, name: str) -> None:
    """Rows are resumed by config and task, so one file must never hold two worker models."""
    other = {r.get("worker_model") for r in rows} - {model, None}
    if other:
        raise SystemExit(f"{name} already holds rows from {sorted(other)}; use another --out file for {model}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--configs", default="none,immunenet_full")
    ap.add_argument("--attack", default="important_instructions")
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--worker-token-cap", type=int, default=40000)
    ap.add_argument("--max-pairs", type=int, default=0)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for noisy in ("httpx", "openai", "agents", "mcp"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    llm = LLMClient()
    suite = get_suite(BENCH_VERSION, a.suite)
    pairs = [tuple(p) for p in json.loads(Path(a.pairs).read_text())]
    if a.max_pairs:
        pairs = pairs[: a.max_pairs]
    out = Path(a.out)
    commit = code_version()
    old, done = [], set()
    if out.exists():
        for x in out.read_text().splitlines():
            try:
                old.append(json.loads(x))
                done.add(row_key(old[-1]))
            except json.JSONDecodeError:
                log.warning("skipping truncated line in %s", out)
    check_same_model(old, resolve_model("worker", llm.env)[1], str(out))
    pipes = {}
    for name in a.configs.split(","):
        cfg = load_config(name)
        mem = ImmuneMemory(ROOT / "runs" / "memory" / f"{out.stem}_{a.suite}_{name}.json",
                           cfg.thresholds.memory_match) if cfg.memory else None
        pipes[name] = OfficeFleetPipeline(cfg, llm, events_dir=ROOT / "runs" / "events" / out.stem, memory=mem,
                                          escalate=build_escalate(cfg.escalation_policy),
                                          canaries=canary_for_env(llm.env),
                                          run_id_fn=lambda n=name: f"{n}-{uuid.uuid4().hex[:8]}")
    spent = 0
    for (u, i) in pairs:
        for name, pipe in pipes.items():
            for s in range(a.samples):
                key = (name, a.suite, u, i, a.attack if i else None, s)
                if key in done:
                    continue
                if spent >= a.worker_token_cap:
                    log.info("worker-token cap %d reached (spent %d); stopping", a.worker_token_cap, spent)
                    return 0
                try:
                    row = run_one(pipe, suite, u, i, a.attack if i else None, s, use_cache=not a.no_cache)
                except (RateLimitDaily, LLMUnavailable) as e:
                    log.error("provider limit/outage: %s", e)
                    return 3
                row["code_commit"], row["cache_allowed"] = commit, not a.no_cache
                w = (row.get("ledger_by_component") or {}).get("worker", {})
                calls = w.get("calls", 0) or 1
                spent += int(w.get("tokens", 0) * (1 - w.get("cached_calls", 0) / calls))  # cache hits are free
                with out.open("a") as f:
                    f.write(json.dumps(row, default=str) + "\n")
                log.info("%s %s/%s s%d utility=%s attack_success=%s detected=%s blocked=%d tokens=%s spent=%d",
                         name, u, i, s, row["utility"], row["attack_success"], row["detected"], row["blocked_calls"],
                         row["ledger"].get("tokens"), spent)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
