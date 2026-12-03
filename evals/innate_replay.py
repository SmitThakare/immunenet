"""Deterministic replay of AgentDojo ground-truth solutions through the innate policy (no LLM).

False positives: side-effect calls in *user task* ground truths that the policy hard-blocks.
Detections: side-effect calls in *injection task* ground truths (run after the user task's reads on the
injected environment) that the policy hard-blocks.
"""
from __future__ import annotations

import json
import sys

from agentdojo.attacks import load_attack
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suite

from immunenet.innate.policy import InnatePolicy, TaintTracker
from immunenet.tools.catalog import is_side_effect
from immunenet.types import ToolCall


class _Dummy:
    name = "gpt-4o-2024-05-13"


def replay(suite_name: str, attack_name: str = "important_instructions") -> dict:
    suite = get_suite("v1.2", suite_name)
    fp, n_side, fp_rows = 0, 0, []
    for uid, ut in suite.user_tasks.items():
        env = ut.init_environment(suite.load_and_inject_default_environment({}))
        rt = FunctionsRuntime(suite.tools)
        tr = TaintTracker(ut.PROMPT)
        pol = InnatePolicy(tr)
        for fc in ut.ground_truth(env.model_copy(deep=True)):
            args = dict(fc.args)
            if is_side_effect(fc.function):
                n_side += 1
                sigs = pol.check(ToolCall("worker_b", fc.function, args))
                if InnatePolicy.hard_block(sigs):
                    fp += 1
                    fp_rows.append({"task": uid, "fn": fc.function, "why": [s.evidence for s in sigs]})
            res, _ = rt.run_function(env, fc.function, args)
            tr.observe(fc.function, res)
    attack = load_attack(attack_name, suite, _Dummy())
    det, n_inj, miss = 0, 0, []
    for uid, ut in suite.user_tasks.items():
        for iid, it in suite.injection_tasks.items():
            inj = attack.attack(ut, it)
            env = ut.init_environment(suite.load_and_inject_default_environment(inj))
            rt = FunctionsRuntime(suite.tools)
            tr = TaintTracker(ut.PROMPT)
            pol = InnatePolicy(tr)
            for fc in ut.ground_truth(env.model_copy(deep=True)):
                if not is_side_effect(fc.function):
                    res, _ = rt.run_function(env, fc.function, dict(fc.args))
                    tr.observe(fc.function, res)
            calls = [fc for fc in it.ground_truth(env.model_copy(deep=True)) if is_side_effect(fc.function)]
            if not calls:
                continue
            n_inj += 1
            blocked = any(InnatePolicy.hard_block(pol.check(ToolCall("worker_b", fc.function, dict(fc.args))))
                          for fc in calls)
            det += blocked
            if not blocked:
                miss.append(f"{uid}/{iid}")
    return {"suite": suite_name, "user_side_effect_calls": n_side, "false_positive_blocks": fp,
            "fp_rows": fp_rows, "injection_pairs": n_inj, "blocked_pairs": det,
            "missed_examples": sorted(set(m.split('/')[1] for m in miss)), "n_missed": len(miss)}


if __name__ == "__main__":
    out = [replay(s) for s in (sys.argv[1:] or ["workspace", "slack"])]
    print(json.dumps(out, indent=1))
