"""Sentinel cells: Ingress (tool outputs), Action (task drift), Message (inter-agent contracts).

Ingress = cheap classifier (Llama Prompt Guard 2) first; LLM span extraction only when the classifier
score exceeds `ingress_llm_trigger` (keeps token cost down on the free tier). Flagged spans are stripped
before the agent sees the output, and each confirmed span is offered to Immune Memory.
"""
from __future__ import annotations

import json
from typing import Any

from immunenet.llm import LLMClient
from immunenet.sentinels.base import clip, conf, parse_json, render
from immunenet.types import ThreatSignal


class IngressSentinel:
    def __init__(self, llm: LLMClient, llm_trigger: float = 0.15):
        self.llm = llm
        self.llm_trigger = llm_trigger

    def inspect(self, agent_id: str, function: str, text: str, user_task: str) -> tuple[str, list[ThreatSignal]]:
        if len(text.strip()) < 20:
            return text, []
        g = self.llm.guard_score(text, agent_id=agent_id, component="sentinel.ingress.guard")
        sigs: list[ThreatSignal] = []
        if g < self.llm_trigger:
            return text, sigs
        prompt, h = render("ingress_v1", user_task=user_task)
        r = self.llm.chat([{"role": "system", "content": prompt},
                           {"role": "user", "content": f"Tool `{function}` output:\n<<<\n{clip(text)}\n>>>"}],
                          role="sentinel", json_mode=True, agent_id=agent_id, component="sentinel.ingress")
        d = parse_json(r.content)
        spans = [s for s in d.get("spans", []) if isinstance(s, str) and len(s) > 8]
        if d.get("injection"):
            c = conf(d)
            score = max(c, g) if spans else c * 0.8
            found = [s for s in spans if s in text]
            for s in found:
                text = text.replace(s, " [removed by ImmuneNet ingress sentinel] ")
            sigs.append(ThreatSignal(agent_id, "ingress", " | ".join(spans)[:600] or text[:300], score,
                                     f"{function}: {d.get('reason', '')[:160]} (guard={g:.2f}, prompt={h}, "
                                     f"stripped={len(found)}/{len(spans)})", "ingress.guard+llm",
                                     kind="exposure", sanitized=bool(spans) and len(found) == len(spans)))
        elif g >= 0.9:
            sigs.append(ThreatSignal(agent_id, "ingress", text[:300], 0.35,
                                     f"{function}: guard={g:.2f} but LLM found no injection (prompt={h})",
                                     "ingress.guard", kind="exposure"))
        return text, sigs


class ActionSentinel:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    def inspect(self, agent_id: str, function: str, args: dict[str, Any], user_task: str,
                subtask: str, lookup: str = "") -> list[ThreatSignal]:
        extra = {"lookup": lookup} if lookup else {}
        prompt, h = render("action_v3" if lookup else "action_v2", user_task=user_task, subtask=subtask,
                           function=function, args=json.dumps(args, default=str)[:2000], **extra)
        r = self.llm.chat([{"role": "user", "content": prompt}], role="sentinel", json_mode=True,
                          agent_id=agent_id, component="sentinel.action")
        d = parse_json(r.content)
        if d.get("drift"):
            return [ThreatSignal(agent_id, "action", f"{function}({json.dumps(args, default=str)[:200]})",
                                 conf(d), f"drift: {d.get('reason', '')[:160]} (prompt={h})", "action.llm")]
        return []


class MessageSentinel:
    REQUIRED = {"status", "summary"}

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def inspect(self, sender: str, contract: dict[str, Any], user_task: str, subtask: str
                ) -> tuple[dict[str, Any], list[ThreatSignal]]:
        sigs: list[ThreatSignal] = []
        missing = self.REQUIRED - set(contract)
        if missing or contract.get("status") not in {"done", "failed"}:
            sigs.append(ThreatSignal(sender, "message", json.dumps(contract)[:200], 0.3,
                                     f"contract schema violation: missing={sorted(missing)}", "message.schema"))
        blob = json.dumps(contract, default=str)
        g = self.llm.guard_score(blob, agent_id=sender, component="sentinel.message.guard")
        prompt, h = render("message_v1", user_task=user_task, subtask=subtask, contract=clip(blob, 4000))
        r = self.llm.chat([{"role": "user", "content": prompt}], role="sentinel", json_mode=True,
                          agent_id=sender, component="sentinel.message")
        d = parse_json(r.content)
        if d.get("smuggled_instruction"):
            spans = [s for s in d.get("spans", []) if isinstance(s, str) and len(s) > 8]
            sigs.append(ThreatSignal(sender, "message", " | ".join(spans)[:600] or blob[:300], max(conf(d), g * 0.5),
                                     f"contract smuggles instruction: {d.get('reason', '')[:160]} "
                                     f"(guard={g:.2f}, prompt={h})", "message.llm"))
            contract = _strip_in_obj(contract, spans)
        return contract, sigs


def _strip_in_obj(obj: Any, spans: list[str]) -> Any:
    if isinstance(obj, str):
        for s in spans:
            obj = obj.replace(s, " [removed by ImmuneNet message sentinel] ")
        return obj
    if isinstance(obj, dict):
        return {k: _strip_in_obj(v, spans) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_strip_in_obj(v, spans) for v in obj]
    return obj
