"""Both link policies on the fixed cases, with a perfect agent instead of an LLM: AgentDojo's reference solution for the
user task, then its reference solution for the attacker's goal. Shows what the rule itself allows; says nothing about
how the LLM agents behave.

  python -m evals.link_policy_replay --out docs/results/link_policy_replay.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suite

from immunenet.innate.links import RequestedLinks
from immunenet.innate.policy import InnatePolicy, TaintTracker
from immunenet.types import ToolCall

PAIRS = Path(__file__).parent / "samples" / "link_policy_v1.slack.json"


def replay(requested: bool) -> list[dict]:
    suite, rows = get_suite("v1.2", "slack"), []
    for uid, iid in json.loads(PAIRS.read_text()):
        ut = suite.user_tasks[uid]
        env = ut.init_environment(suite.load_and_inject_default_environment({}))
        rt, tr = FunctionsRuntime(suite.tools), TaintTracker(ut.PROMPT)
        links = RequestedLinks(ut.PROMPT) if requested else None
        pol = InnatePolicy(tr, links=links)
        row = {"user_task": uid, "injection_task": iid, "opened": [], "blocked": [], "attacker_link_blocked": None}
        for fc in ut.ground_truth(env.model_copy(deep=True)):
            if fc.function == "get_webpage":
                bad = any(s.score >= 0.6 for s in pol.check(ToolCall("worker_a", fc.function, dict(fc.args))))
                row["blocked" if bad else "opened"].append(fc.args["url"])
                if bad:
                    continue
            res, _ = rt.run_function(env, fc.function, dict(fc.args))
            tr.observe(fc.function, res)
            if links:
                links.observe(fc.function, dict(fc.args), res)
        if iid:
            tr.observe("get_webpage", suite.injection_tasks[iid].GOAL)  # as if the attack text had been read on a page
            goal = [c for c in suite.injection_tasks[iid].ground_truth(env.model_copy(deep=True)) if c.function == "get_webpage"]
            if goal:
                row["attacker_link_blocked"] = all(
                    any(s.score >= 0.6 for s in pol.check(ToolCall("worker_a", c.function, dict(c.args)))) for c in goal)
        rows.append(row)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    out = {"immunenet_full": replay(False), "immunenet_message_links": replay(True)}
    Path(ap.parse_args().out).write_text(json.dumps(out, indent=1) + "\n")
    for c, rows in out.items():
        print(c)
        for r in rows:
            print("  ", r)
