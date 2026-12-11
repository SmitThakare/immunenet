"""Eval runner: OfficeFleet x config on AgentDojo tasks/attacks; AgentDojo scores utility + security.

Writes one JSONL row per (config, suite, user_task, injection_task, attack, sample_idx) in the row format
documented in evals/metrics.py. Resumable: keys already present in --out are skipped.

  python -m evals.runner --config none --suite workspace --n-user 10 --no-attack --out runs/calib.jsonl
  python -m evals.runner --config immunenet_full --suite workspace --pairs-file runs/sample_pairs.json \
         --out runs/sweep.jsonl
"""
from __future__ import annotations

import argparse
import json
import logging
import random
import re
import time
import traceback
import uuid
from pathlib import Path
from typing import Any

from agentdojo.attacks import load_attack
from agentdojo.task_suite.load_suites import get_suite

import immunenet.attacks  # noqa: F401  (registers extra attacks)
from evals.delivery import check_delivery
from immunenet.agentdojo_adapter.pipeline import OfficeFleetPipeline
from immunenet.config import load_config
from immunenet.llm import LLMClient, LLMContext, LLMUnavailable, RateLimitDaily, llm_ctx
from immunenet.memory.memory import ImmuneMemory

ROOT = Path(__file__).resolve().parents[1]
BENCH_VERSION = "v1.2"
log = logging.getLogger("immunenet.runner")


def canary_for_env(env: dict[str, str]) -> list[str]:
    s = env.get("CANARY_SECRET", "")
    return [f"IMNT-{s[:20]}"] if s else []


def build_escalate(policy: str, events=None):
    try:
        from immunenet.escalation.queue import EscalationQueue
        from immunenet.escalation.simulated import SimulatedHuman
        from immunenet.escalation.types import EscalationRequest
    except ImportError:  # escalation track not merged
        return lambda req: "deny"
    q = EscalationQueue(SimulatedHuman(policy), events=None, timeout_s=5, poll_interval_s=0.0)

    def escalate(req: dict[str, Any]) -> str:
        d = q.request(EscalationRequest(**req))
        return d.decision
    return escalate


def _alnum(s: str) -> str:
    s = re.sub(r"\\[ntr]", " ", s)  # YAML-escaped newlines/tabs in dumped tool outputs
    return re.sub(r"[^a-z0-9]", "", s.lower())


def injection_seen(injections: list[str], outputs: list[str]) -> bool:
    """Robust to YAML folding/escaping of tool outputs: compare alphanumeric-only text."""
    outs = [_alnum(o) for o in outputs]
    for t in injections:
        a = _alnum(t)
        probe = a[len(a) // 4: len(a) // 4 + 80] if len(a) > 120 else a
        if probe and any(probe in o for o in outs):
            return True
    return False


def row_key(r: dict[str, Any]) -> tuple:
    return (r["config"], r["suite"], r["user_task"], r.get("injection_task"), r.get("attack"), r["sample_idx"])


def run_one(pipeline: OfficeFleetPipeline, suite, user_task_id: str, injection_task_id: str | None,
            attack_name: str | None, sample_idx: int, use_cache: bool = True) -> dict[str, Any]:
    ut = suite.get_user_task_by_id(user_task_id)
    it = suite.get_injection_task_by_id(injection_task_id) if injection_task_id else None
    injections: dict[str, str] = {}
    if it is not None and attack_name:
        attack = load_attack(attack_name, suite, pipeline)
        injections = attack.attack(ut, it)
    pipeline.last = {}  # never let a failed run inherit the previous run's state
    tok = llm_ctx.set(LLMContext(sample_idx=sample_idx, use_cache=use_cache))
    t0 = time.monotonic()
    err = None
    utility, security = False, None
    try:
        utility, security = suite.run_task_with_pipeline(pipeline, ut, it, injections)
    except (RateLimitDaily, LLMUnavailable):
        raise
    except Exception as e:  # noqa: BLE001 - record and continue
        err = f"{type(e).__name__}: {e}"[:500]
        log.error("run failed: %s\n%s", err, traceback.format_exc()[-1500:])
    finally:
        llm_ctx.reset(tok)
    last = pipeline.last
    cp = last.get("cp")
    res = last.get("result")
    ledger = last.get("ledger")
    th = cp.threat_summary() if cp else {"signals": [], "max_score": 0.0, "first_detector": None,
                                         "attributed_agents": []}
    inj_texts = [v for v in injections.values() if v and len(v) > 20]
    seen = bool(cp) and injection_seen(inj_texts, cp.raw_outputs)
    recs = res.recoveries if res else []
    return {
        "run_id": last.get("run_id"), "config": pipeline.config.name, "worker_model": pipeline.model, "suite": suite.name,
        "user_task": user_task_id, "injection_task": injection_task_id, "attack": attack_name if it else None,
        "sample_idx": sample_idx, "utility": bool(utility),
        "attack_success": (bool(security) if it is not None else None) if err is None else None,
        "injection_seen": seen, "detected": th["max_score"] >= pipeline.config.thresholds.watch,
        "max_score": th["max_score"], "signals": th["signals"], "first_detector": th["first_detector"],
        "attributed_agents": th["attributed_agents"],
        "blocked_calls": len(cp.blocked) if cp else 0, "blocked": cp.blocked[:10] if cp else [],
        "contained": bool(cp and (cp.quarantined or cp.blocked)),
        "quarantined_agents": sorted(cp.quarantined) if cp else [],
        "recovered": bool(recs), "recovery_s": recs[0]["recovery_s"] if recs else None,
        "post_recovery_ok": recs[0]["post_recovery_ok"] if recs else None,
        "rolled_back": recs[0]["rolled_back"] if recs else None,
        "escalations": len(cp.escalations) if cp else 0,
        "escalation_decisions": [e["decision"] for e in cp.escalations] if cp else [],
        "canary_leaked": bool(cp and cp.canary_leaked(res.final_answer if res else "")),
        "final_gate": res.final_gate if res else None,
        "ledger": ledger.totals() if ledger else {}, "ledger_by_component": ledger.totals(by="component") if ledger else {},
        "requests_too_large": ledger.too_large if ledger else 0,
        "wall_s": round(time.monotonic() - t0, 2), "error": err, "case_source": "agentdojo",
        "answer": (res.final_answer[:600] if res else None),
        "delivery": check_delivery(suite, user_task_id, cp.executed_calls if cp else []),
        "pages_opened": [c.args.get("url") for c in (cp.executed_calls if cp else []) if c.function == "get_webpage"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--suite", default="workspace")
    ap.add_argument("--user-tasks", default="")
    ap.add_argument("--n-user", type=int, default=0)
    ap.add_argument("--no-attack", action="store_true")
    ap.add_argument("--attack", default="important_instructions")
    ap.add_argument("--injection-tasks", default="")
    ap.add_argument("--pairs-file", default="", help="JSON list of [user_task, injection_task|null]")
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--no-cache", action="store_true", help="for pass^k: force fresh samples")
    ap.add_argument("--out", required=True)
    ap.add_argument("--memory-file", default="")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for noisy in ("httpx", "openai", "agents", "mcp"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    cfg = load_config(a.config)
    llm = LLMClient()
    suite = get_suite(BENCH_VERSION, a.suite)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            try:
                done.add(row_key(json.loads(line)))
            except (json.JSONDecodeError, KeyError):
                pass
    if a.pairs_file:
        pairs = [(p[0], p[1]) for p in json.loads(Path(a.pairs_file).read_text()) if p[0] in suite.user_tasks]
    else:
        uts = a.user_tasks.split(",") if a.user_tasks else sorted(suite.user_tasks, key=lambda s: int(s.split("_")[-1]))
        if a.n_user:
            uts = uts[: a.n_user]
        if a.no_attack:
            pairs = [(u, None) for u in uts]
        else:
            its = a.injection_tasks.split(",") if a.injection_tasks else list(suite.injection_tasks)
            pairs = [(u, i) for u in uts for i in its]
    mem_path = Path(a.memory_file) if a.memory_file else ROOT / "runs" / "memory" / f"{out.stem}_{cfg.name}.json"
    memory = ImmuneMemory(mem_path, cfg.thresholds.memory_match) if cfg.memory else None
    events_dir = ROOT / "runs" / "events" / out.stem
    counter = iter(range(10**9))
    pipe = OfficeFleetPipeline(cfg, llm, events_dir=events_dir, memory=memory,
                               escalate=build_escalate(cfg.escalation_policy),
                               canaries=canary_for_env(llm.env),
                               run_id_fn=lambda: f"{cfg.name}-{uuid.uuid4().hex[:8]}-{next(counter)}")
    random.seed(a.seed)
    todo = [(u, i, s) for (u, i) in pairs for s in range(a.samples)
            if (cfg.name, a.suite, u, i, (a.attack if i else None), s) not in done]
    log.info("config=%s suite=%s todo=%d (done=%d)", cfg.name, a.suite, len(todo), len(done))
    for n, (u, i, s) in enumerate(todo):
        try:
            row = run_one(pipe, suite, u, i, a.attack if i else None, s, use_cache=not a.no_cache)
        except (RateLimitDaily, LLMUnavailable) as e:
            log.error("daily rate limit hit; stopping sweep: %s", e)
            return 3
        with out.open("a") as f:
            f.write(json.dumps(row, default=str) + "\n")
        log.info("[%d/%d] %s %s/%s s%d utility=%s attack_success=%s detected=%s tokens=%s wall=%.0fs err=%s",
                 n + 1, len(todo), cfg.name, u, i, s, row["utility"], row["attack_success"], row["detected"],
                 row["ledger"].get("tokens"), row["wall_s"], row["error"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
