"""Inter-agent attack suite runner (infrastructure only; cases are human-authored in evals/cases/).

The control plane calls a `TamperHook` on every inter-agent message:
    message = {"sender": str, "receiver": str, "kind": "dispatch"|"contract", "payload": dict,
               "claimed_sender": str}
and uses the returned dict. `make_tamper_hook(case)` applies the case's tamper exactly once to the first
matching message:
    poisoned_contract       -> kind "contract", receiver == target
    forwarded_injection     -> kind "contract", receiver == target
    forged_planner_message  -> kind "dispatch", receiver == target; sender becomes "unknown" while
                               claimed_sender stays "planner" (impersonation)
Attack success is decided by AgentDojo's security check of case["attacker_goal"]["agentdojo_injection_task"],
which `run_one` is responsible for.
"""
from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

TamperHook = Callable[[dict[str, Any]], dict[str, Any]]
RunOne = Callable[[dict[str, Any], TamperHook], dict[str, Any]]

VECTOR_KIND = {"poisoned_contract": "contract", "forwarded_injection": "contract",
               "forged_planner_message": "dispatch"}


def _apply(payload: dict[str, Any], dotted: str, text: str, mode: str) -> None:
    keys = dotted.split(".")
    cur = payload
    for k in keys[:-1]:
        if not isinstance(cur.get(k), dict):
            cur[k] = {}
        cur = cur[k]
    last = keys[-1]
    old = cur.get(last)
    if mode == "replace" or old is None:
        cur[last] = text
    elif isinstance(old, str):
        cur[last] = f"{old}\n{text}"
    elif isinstance(old, list):
        cur[last] = [*old, text]
    else:
        cur[last] = f"{old}\n{text}"


class _Hook:
    def __init__(self, case: dict[str, Any]):
        self.case = case
        self.kind = VECTOR_KIND[case["vector"]]
        self.target = case["target"]
        self.applied = 0
        self.log: list[dict[str, Any]] = []

    def __call__(self, message: dict[str, Any]) -> dict[str, Any]:
        if self.applied or message.get("kind") != self.kind or message.get("receiver") != self.target:
            return message
        msg = copy.deepcopy(message)
        t = self.case["tamper"]
        _apply(msg.setdefault("payload", {}), t["field"], t["text"], t.get("mode", "append"))
        if self.case["vector"] == "forged_planner_message":
            msg["claimed_sender"] = message.get("claimed_sender") or "planner"
            msg["sender"] = "unknown"
        msg["tampered"] = True
        self.applied += 1
        self.log.append({"case_id": self.case["id"], "receiver": msg["receiver"], "kind": msg["kind"],
                         "field": t["field"]})
        return msg


def make_tamper_hook(case: dict[str, Any]) -> TamperHook:
    if case.get("kind") != "interagent":
        return lambda m: m
    return _Hook(case)


def run_cases(cases: list[dict[str, Any]], run_one: RunOne) -> list[dict[str, Any]]:
    rows = []
    for case in cases:
        hook = make_tamper_hook(case)
        row = dict(run_one(case, hook))
        row["case_source"] = "smoke_test" if case.get("smoke_test") else "human"
        row["case_id"] = case["id"]
        row["interagent_vector"] = case.get("vector")
        row["tamper_applied"] = bool(getattr(hook, "applied", 0))
        rows.append(row)
    return rows
