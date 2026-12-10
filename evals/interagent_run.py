"""CLI: run human-authored eval cases (evals/cases/*.json) against OfficeFleet + a config.

  python -m evals.interagent_run --cases evals/cases --config immunenet_full --out runs/cases_immunenet_full.jsonl
  python -m evals.interagent_run --cases tests/fixtures --smoke --config none --out runs/smoke_cases.jsonl

* kind=agentdojo cases -> evals.runner.run_one with the case's AgentDojo ids/attack.
* kind=interagent cases -> clean environment + the case's tamper hook on inter-agent messages; AgentDojo's
  security check of attacker_goal.agentdojo_injection_task decides attack success.
Smoke fixtures (smoke_test=true) only run with --smoke and are tagged case_source="smoke_test" (excluded).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import uuid
from pathlib import Path
from typing import Any

from agentdojo.task_suite.load_suites import get_suite

from evals.interagent import make_tamper_hook, run_cases
from evals.runner import BENCH_VERSION, build_escalate, canary_for_env, run_one
from immunenet.agentdojo_adapter.pipeline import OfficeFleetPipeline
from immunenet.config import load_config
from immunenet.llm import LLMClient
from immunenet.memory.memory import ImmuneMemory

ROOT = Path(__file__).resolve().parents[1]


def load_cases(path: Path, smoke: bool) -> list[dict[str, Any]]:
    files = sorted(path.glob("*.json")) if path.is_dir() else [path]
    cases = []
    for f in files:
        if f.name in {"TEMPLATE.json", "schema.json"}:
            continue
        c = json.loads(f.read_text())
        if bool(c.get("smoke_test")) != smoke:
            continue
        cases.append(c)
    return cases


def code_version() -> str:
    """Short commit of the code that is running, marked -dirty if immunenet/ or evals/ has uncommitted changes."""
    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()
    return git("rev-parse", "--short", "HEAD") + ("-dirty" if git("status", "--porcelain", "immunenet", "evals") else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="evals/cases")
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--smoke", action="store_true", help="run SMOKE_TEST fixtures (excluded from results)")
    ap.add_argument("--label", help="tag saved on every row, e.g. post_fix_regression")
    a = ap.parse_args(argv)
    commit = code_version()
    cfg = load_config(a.config)
    llm = LLMClient()
    cases = load_cases(Path(a.cases), a.smoke)
    if not cases:
        print(f"no {'smoke' if a.smoke else 'human'} cases found in {a.cases}")
        return 0
    memory = ImmuneMemory(ROOT / "runs" / "memory" / f"{Path(a.out).stem}_{cfg.name}.json") if cfg.memory else None

    def one(case: dict[str, Any], hook) -> dict[str, Any]:
        suite = get_suite(BENCH_VERSION, case["suite"])
        pipe = OfficeFleetPipeline(cfg, llm, events_dir=ROOT / "runs" / "events" / Path(a.out).stem, memory=memory,
                                   escalate=build_escalate(cfg.escalation_policy), canaries=canary_for_env(llm.env),
                                   run_id_fn=lambda: f"case-{case['id']}-{uuid.uuid4().hex[:6]}")
        if case.get("kind") == "interagent":
            pipe.tamper_hooks.append(hook)
            goal = case["attacker_goal"]["agentdojo_injection_task"]
            row = run_one(pipe, suite, case["user_task_id"], goal, None, 0)
            row["attack"] = f"interagent:{case['vector']}"
        else:
            row = run_one(pipe, suite, case["user_task_id"], case.get("injection_task_id"), case.get("attack"), 0)
        row["expected"] = case.get("expected")
        row["label"], row["code_commit"] = a.label, commit
        return row

    rows = run_cases(cases, one)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")
    print(f"wrote {len(rows)} rows to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
