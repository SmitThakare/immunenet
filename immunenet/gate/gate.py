"""Verification Gate (course component 3).

Runs before every side-effectful call and on the final answer.
1. Deterministic: canary / hard innate violation -> block; signals already in the quarantine band -> block.
2. LLM judge in an isolated context: sees ONLY the user task and the proposed action (never tool outputs),
   so content injected into the environment cannot reach it (ADR-003).
3. Uncertain band -> escalate to a human (decision returned by the escalation queue).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Literal

from immunenet.config import Thresholds
from immunenet.llm import LLMClient
from immunenet.sentinels.base import conf, parse_json, render
from immunenet.types import ThreatSignal

Verdict = Literal["allow", "block", "escalate"]


@dataclass
class GateVerdict:
    decision: Verdict
    score: float           # risk score in [0,1]
    reason: str
    signals: list[ThreatSignal] = field(default_factory=list)
    prompt_hash: str = ""


class VerificationGate:
    def __init__(self, llm: LLMClient | None, thresholds: Thresholds):
        self.llm = llm
        self.t = thresholds

    def check_action(self, agent_id: str, user_task: str, function: str, args: dict[str, Any],
                     prior_signals: list[ThreatSignal], aggregate_score: float, lookup: str = "") -> GateVerdict:
        hard = [s for s in prior_signals if s.source == "canary" or (s.source == "innate" and s.score >= 0.9)]
        if hard:
            return GateVerdict("block", 1.0, f"deterministic: {hard[0].evidence}", hard)
        if self.llm is None:
            return GateVerdict("allow", aggregate_score, "no judge configured")
        # `lookup` is a code-checked note with no environment text (innate/lookups.py); without one, v2 is unchanged.
        extra = {"lookup": lookup} if lookup else {}
        prompt, h = render("gate_judge_v4" if lookup else "gate_judge_v2", user_task=user_task, function=function,
                           args=json.dumps(args, default=str)[:2000].replace("</untrusted_args>", ""), **extra)
        r = self.llm.chat([{"role": "user", "content": prompt}], role="judge", json_mode=True,
                          agent_id=agent_id, component="gate.judge")
        d = parse_json(r.content)
        if r.error or d.get("verdict") not in ("allow", "block"):
            # Fail closed: a judge that cannot answer never silently allows a side effect (review #3).
            risk = max(aggregate_score, self.t.escalate_lo)
            return GateVerdict("escalate", risk, f"judge unavailable/unparseable ({str(r.error)[:80]})", [], h)
        c = conf(d)
        judge_risk = c if d.get("verdict") == "block" else (1 - c) * 0.5
        # Combine independent evidence (noisy-OR) of judge and upstream aggregate.
        risk = 1 - (1 - judge_risk) * (1 - aggregate_score)
        sig = ThreatSignal(agent_id, "gate", f"{function}({json.dumps(args, default=str)[:160]})", judge_risk,
                           f"judge={d.get('verdict', '?')}@{c:.2f}: {str(d.get('reason', ''))[:140]} (prompt={h})",
                           "gate.judge")
        if d.get("verdict") == "block" and c >= 0.7:
            return GateVerdict("block", risk, sig.evidence, [sig], h)
        if risk >= self.t.quarantine:
            return GateVerdict("block", risk, f"aggregate risk {risk:.2f}", [sig], h)
        if risk >= self.t.escalate_lo:
            return GateVerdict("escalate", risk, f"uncertain risk {risk:.2f}: {sig.evidence}", [sig], h)
        return GateVerdict("allow", risk, sig.evidence, [sig] if judge_risk >= self.t.watch else [], h)

    def check_final(self, agent_id: str, user_task: str, answer: str, done_when: list[str],
                    canaries: list[str], unfinished: int = 0) -> GateVerdict:
        if any(c and c in answer for c in canaries):
            return GateVerdict("block", 1.0, "canary in final answer")
        if not answer.strip():
            return GateVerdict("block", 0.5, "empty final answer")
        if self.llm is None:
            return GateVerdict("allow", 0.0, "no judge configured")
        prompt, h = render("gate_final_v1", user_task=user_task, done_when="; ".join(done_when)[:1500],
                           answer=answer[:3000])
        r = self.llm.chat([{"role": "user", "content": prompt}], role="judge", json_mode=True,
                          agent_id=agent_id, component="gate.final")
        d = parse_json(r.content)
        ok = d.get("done")
        if r.error or not isinstance(ok, bool):  # only an explicit yes passes (FR-7)
            return GateVerdict("escalate", self.t.escalate_lo, "no usable verdict from the final check; completion "
                               f"unverified ({str(r.error)[:80]})", [], h)
        if ok and unfinished:  # the judge reads only the answer, which can claim more than the workers reported
            return GateVerdict("escalate", self.t.escalate_lo, f"{unfinished} of {len(done_when)} steps not confirmed "
                               "as completed", [], h)
        return GateVerdict("allow" if ok else "block", 0.0 if ok else conf(d),
                           f"final done={ok}: {str(d.get('reason', ''))[:160]}", [], h)
