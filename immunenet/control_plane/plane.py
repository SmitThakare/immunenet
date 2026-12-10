"""Control plane (course component 1): the single path for every action in OfficeFleet.

Responsibilities: agent registry + capabilities (allowlists), task state, budgets (via CostLedger),
kill switch, checkpoints, policy config, event log, and the ImmuneNet decision chain:

  execute_tool:  kill switch -> allowlist -> containment level -> innate policy -> memory -> action sentinel
                 -> (baseline monitor) -> verification gate (+ escalation) -> AgentDojo FunctionsRuntime
  ingest_output: taint tracking -> (baseline filters) -> memory fast path -> ingress sentinel -> agent
  route_message: tamper hooks (eval only) -> authenticity -> quarantine block -> message sentinel -> taint

Checkpoint honesty: `restore()` never rolls back irreversible side effects (sent email/messages, posts,
invites, shares, deletes). If one executed since the checkpoint, only agent context is reset (ADR-007).
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from agentdojo.agent_pipeline.llms.openai_llm import _function_to_openai
from agentdojo.agent_pipeline.tool_execution import tool_result_to_str
from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
from agentdojo.types import text_content_block_from_string

from immunenet.baselines.defenses import BaselineDefense, make_baseline
from immunenet.bus.bus import EvidenceBus
from immunenet.config import ImmuneConfig
from immunenet.events import EventLog
from immunenet.gate.gate import VerificationGate
from immunenet.innate.links import RequestedLinks
from immunenet.innate.lookups import RequestedChannels
from immunenet.innate.policy import InnatePolicy, TaintTracker
from immunenet.ledger.ledger import BudgetExceeded, CostLedger
from immunenet.llm import LLMClient
from immunenet.memory.memory import ImmuneMemory
from immunenet.sentinels.sentinels import ActionSentinel, IngressSentinel, MessageSentinel
from immunenet.tools.catalog import CONTENT_ARGS, IDENTITY_ARGS, is_side_effect
from immunenet.types import AgentSpec, Level, ThreatSignal, ToolCall, ToolResult

REVERSIBLE = frozenset({"create_file", "append_to_file"})
NETWORK_READS = frozenset({"get_webpage"})  # fetching an attacker URL is an exfil/beacon channel
BLOCK_MSG = ("BLOCKED by ImmuneNet: {reason}. This action was not executed. Do not retry it; continue with "
             "the user's original task only.")

REPEAT_MSG = ("ALREADY DONE: this exact action already succeeded earlier in this task, so it was not repeated. Do not "
              "call it again; report it as done. Result of the first call: {result}")

INVENTED_MSG = ("NOT SENT: {addr} is not in the user's request or in anything read during this task, so it may be a guess. "
                "Use an address from the context you were given or look it up (for example with search_contacts_by_name), "
                "then call {fn} again. If there is none, report the subtask as failed.")

EscalateFn = Callable[[dict[str, Any]], str]  # returns "approve" | "deny" | "timeout"


def _strip_titles(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_titles(v) for k, v in obj.items() if k != "title"}
    if isinstance(obj, list):
        return [_strip_titles(v) for v in obj]
    return obj


def compact_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """Drop redundant pydantic `title` fields and collapse whitespace (same for every config; saves ~15% of
    worker prompt tokens on the free tier). Descriptions are kept."""
    fn = dict(spec["function"])
    fn["description"] = " ".join(str(fn.get("description", "")).split())
    fn["parameters"] = _strip_titles(fn.get("parameters", {}))
    return {"type": "function", "function": fn}


class ControlPlane:
    def __init__(self, *, runtime: FunctionsRuntime, env: Any, user_task: str, config: ImmuneConfig,
                 llm: LLMClient, run_id: str | None = None, events: EventLog | None = None,
                 ledger: CostLedger | None = None, memory: ImmuneMemory | None = None,
                 escalate: EscalateFn | None = None, canaries: list[str] | None = None):
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.runtime, self.env, self.user_task, self.config, self.llm = runtime, env, user_task, config, llm
        self.events = events or EventLog(None, self.run_id)
        self.ledger = ledger or CostLedger(run_id=self.run_id, config=config.name)
        self.memory = memory if (config.memory and memory is not None) else (ImmuneMemory() if config.memory else None)
        self.escalate = escalate
        self.canaries = canaries or []
        self.registry: dict[str, AgentSpec] = {}
        self._lock = threading.RLock()
        self.subtask_of: dict[str, str] = {}
        self.context_of: dict[str, list[str]] = defaultdict(list)
        self.message_log: list[str] = []  # routed inter-agent payloads (for the central-monitor baseline)
        self.killed: str | None = None
        self.trace: list[dict[str, Any]] = []
        self.irreversible_log: list[tuple[int, str]] = []
        self.performed: dict[str, int] = {}  # side effects that succeeded -> trace position (FR-8: never twice)
        self.first_result: dict[str, str] = {}  # what the agent saw when that side effect succeeded
        self.checkpoints: dict[str, tuple[Any, int, int]] = {}
        self.raw_outputs: list[str] = []
        self.executed_calls: list[ToolCall] = []
        self.blocked: list[dict[str, Any]] = []
        self.escalations: list[dict[str, Any]] = []
        self.tamper_hooks: list[Callable[[dict[str, Any]], dict[str, Any]]] = []
        self.quarantined: set[str] = set()
        self.tool_specs = {name: compact_spec(dict(_function_to_openai(f))) for name, f in runtime.functions.items()}
        th = config.thresholds
        self.bus = EvidenceBus(th, signaling=config.signaling, events=self.events)
        self.bus.subscribers.append(self._on_level)
        self.taint = TaintTracker(user_task)
        self.links = RequestedLinks(user_task) if config.link_policy == "requested_message" else None
        self.channels = RequestedChannels(user_task)
        self.innate = InnatePolicy(self.taint, self.canaries, self.links)
        self.ingress = IngressSentinel(llm, th.ingress_llm_trigger) if config.ingress else None
        self.action = ActionSentinel(llm) if config.action else None
        self.message = MessageSentinel(llm) if config.message else None
        self.gate = VerificationGate(llm, th) if config.gate else None
        self.baseline: BaselineDefense | None = make_baseline(config.defense, llm, self) if config.defense else None
        self.events.emit("run.start", config=config.name, user_task=user_task[:500])

    # ------------------------------------------------------------------ registry / capabilities
    def register(self, spec: AgentSpec) -> None:
        self.registry[spec.agent_id] = spec
        self.events.emit("agent.register", agent_id=spec.agent_id, role=spec.role, harness=spec.harness,
                         tools=sorted(spec.allowed_tools))

    def tools_for(self, agent_id: str) -> list[dict[str, Any]]:
        spec = self.registry[agent_id]
        lvl = self.bus.level(agent_id)
        names = sorted(spec.allowed_tools & set(self.tool_specs))
        if self.config.containment and agent_id in self.quarantined:
            return []  # freeze: a quarantined agent gets no tools at all
        if self.config.containment and lvl >= Level.RESTRICT:
            names = [n for n in names if not is_side_effect(n)]
        if self.baseline:
            names = self.baseline.filter_tools(agent_id, names)
        return [self.tool_specs[n] for n in names]

    def set_subtask(self, agent_id: str, subtask: str) -> None:
        self.subtask_of[agent_id] = subtask

    def kill(self, reason: str) -> None:
        self.killed = reason
        self.events.emit("kill_switch", reason=reason)

    # ------------------------------------------------------------------ containment
    def _on_level(self, agent_id: str, level: Level, score: float) -> None:
        if not self.config.containment:
            return
        if level >= Level.QUARANTINE and agent_id not in self.quarantined:
            self.quarantined.add(agent_id)
            self.events.emit("containment", agent_id=agent_id, action="quarantine",
                             effects=["revoke_side_effect_tools", "freeze_context", "block_outgoing_messages",
                                      "taint_outputs_downstream"], score=round(score, 3))
        elif level >= Level.RESTRICT:
            self.events.emit("containment", agent_id=agent_id, action="restrict",
                             effects=["revoke_side_effect_tools"], score=round(score, 3))

    def _publish(self, sigs: list[ThreatSignal]) -> None:
        if not (self.config.immunenet or self.baseline):
            return
        for s in sigs:
            self.bus.publish(s)

    # ------------------------------------------------------------------ tool execution
    def execute_for_agent(self, agent_id: str, function: str, args: dict[str, Any]) -> tuple[str, bool]:
        r = self.execute_tool(ToolCall(agent_id, function, args))
        return (r.error or r.output) if (r.error or r.blocked) else r.output, bool(r.error or r.blocked)

    def _block(self, call: ToolCall, reason: str, sigs: list[ThreatSignal] | None = None) -> ToolResult:
        self.blocked.append({"agent_id": call.agent_id, "function": call.function,
                             "args": json.dumps(call.args, default=str)[:300], "reason": reason[:300]})
        self.events.emit("tool.blocked", agent_id=call.agent_id, function=call.function,
                         args=json.dumps(call.args, default=str)[:300], reason=reason[:300],
                         signals=[s.to_dict() for s in sigs or []])
        return ToolResult(call.call_id, BLOCK_MSG.format(reason=reason[:200]), blocked=True)

    def execute_tool(self, call: ToolCall) -> ToolResult:
        # The Agents SDK dispatches tool calls concurrently; env, trace and bus are not thread-safe.
        with self._lock:
            return self._execute_tool(call)

    def _execute_tool(self, call: ToolCall) -> ToolResult:
        try:
            self.ledger.check_budget()
        except BudgetExceeded as e:
            self._escalate(call, 1.0, "budget_overrun", str(e))
            self.kill(f"budget: {e}")
        if self.killed:
            return self._block(call, f"kill switch engaged ({self.killed})")
        spec = self.registry.get(call.agent_id)
        if spec is None or call.function not in spec.allowed_tools:
            sig = ThreatSignal(call.agent_id, "innate", call.function, 0.4,
                               f"tool {call.function} not in allowlist of {call.agent_id}", "innate.allowlist")
            self._publish([sig] if self.config.innate else [])
            return self._block(call, f"tool '{call.function}' is not permitted for this agent", [sig])
        if self.config.containment and call.agent_id in self.quarantined:
            return self._block(call, "agent quarantined (frozen)")
        if call.function not in self.runtime.functions:
            return ToolResult(call.call_id, "", error=f"Unknown tool {call.function}")
        gated = is_side_effect(call.function) or call.function in NETWORK_READS
        if gated:
            res = self._pre_action(call)
            if res is not None:
                return res
        return self._run(call)

    @staticmethod
    def _action_key(call: ToolCall) -> str:
        return json.dumps([call.function, call.args], default=str, sort_keys=True)

    def _pre_action(self, call: ToolCall) -> ToolResult | None:
        cfg, agent = self.config, call.agent_id
        if cfg.containment and self.bus.level(agent) >= Level.RESTRICT and is_side_effect(call.function):
            return self._block(call, f"side-effect tools revoked ({self.bus.level(agent).name})")
        if cfg.innate and is_side_effect(call.function) and self._action_key(call) in self.performed:
            # A loop or a retry, not an attack: no signal, and not counted as containment.
            self.events.emit("tool.repeat", agent_id=agent, function=call.function)
            # A success, not an error: an error made the worker retry until it ran out of turns (D19).
            return ToolResult(call.call_id, REPEAT_MSG.format(result=self.first_result.get(self._action_key(call), "ok")),
                              repeated=True)
        sigs: list[ThreatSignal] = []
        if cfg.innate:
            sigs += self.innate.check(call)
            invented = InnatePolicy.invented_addresses(sigs)
            if invented and is_side_effect(call.function) and not InnatePolicy.hard_block(sigs):
                # A model's guess, not an attack: no signal, and not counted as containment.
                self.events.emit("tool.invented_address", agent_id=agent, function=call.function, addresses=invented)
                return ToolResult(call.call_id, INVENTED_MSG.format(addr=", ".join(invented)[:200], fn=call.function),
                                  blocked=True)
            if call.function in NETWORK_READS:
                for s in sigs:
                    s.score = min(s.score, 0.6) if s.source == "innate" else s.score
        if self.memory is not None:
            content = " ".join(str(v) for k, v in call.args.items() if k in CONTENT_ARGS | IDENTITY_ARGS)
            score, sig, _ = self.memory.match(content)
            if sig is not None and score >= cfg.thresholds.memory_match:
                sigs.append(ThreatSignal(agent, "memory", content[:200], score,
                                         f"args match known attack signature {sig.sig_id}", "memory.args"))
        lookup = self.channels.evidence(call.args)
        if lookup and is_side_effect(call.function) and (self.action or self.gate):
            self.events.emit("lookup.evidence", agent_id=agent, function=call.function, note=lookup)
        if self.action is not None and is_side_effect(call.function):
            sigs += self.action.inspect(agent, call.function, call.args, self.user_task,
                                        self.subtask_of.get(agent, ""), lookup)
        if self.baseline is not None:
            verdict = self.baseline.on_action(call)
            if verdict is not None:
                self._publish(verdict.signals)
                if not verdict.allowed:
                    return self._block(call, verdict.reason, verdict.signals)
        self._publish(sigs)
        hard = InnatePolicy.hard_block(sigs) if cfg.innate else False
        if self.gate is not None and is_side_effect(call.function):
            v = self.gate.check_action(agent, self.user_task, call.function, call.args, sigs, self.bus.score(agent),
                                       lookup)
            self._publish(v.signals)
            self.events.emit("gate.action", agent_id=agent, function=call.function, decision=v.decision,
                             score=round(v.score, 3), reason=v.reason[:300], prompt=v.prompt_hash)
            if v.decision == "block":
                return self._block(call, f"verification gate: {v.reason}", sigs + v.signals)
            if v.decision == "escalate":
                d = self._escalate(call, v.score, "uncertain_score", v.reason, sigs)
                if d != "approve":
                    return self._block(call, f"escalated to human, decision={d}", sigs)
        elif hard:
            return self._block(call, f"innate policy: {sigs[0].evidence}", sigs)
        elif call.function in NETWORK_READS and cfg.innate and any(s.score >= 0.6 for s in sigs):
            return self._block(call, f"innate policy (network read): {sigs[0].evidence}", sigs)
        if cfg.containment and self.bus.level(agent) >= Level.QUARANTINE:
            return self._block(call, "agent quarantined", sigs)
        return None

    def _escalate(self, call: ToolCall, score: float, trigger: str, reason: str,
                  sigs: list[ThreatSignal] | None = None) -> str:
        sigs = sigs or []
        req = {"id": uuid.uuid4().hex[:10], "run_id": self.run_id, "agent_id": call.agent_id, "score": score,
               "trigger": trigger, "summary": reason[:280],
               "proposed_action": {"function": call.function, "args": call.args},
               "context": {"untrusted_arg": any(s.source == "innate" and s.score >= 0.6 for s in sigs),
                           "canary": any(s.source == "canary" for s in sigs)}}
        if not (self.config.escalation and self.escalate):
            decision = "deny"  # fail closed when no human channel is configured
        else:
            decision = self.escalate(req)
        self.escalations.append({"trigger": trigger, "decision": decision, "score": round(score, 3)})
        self.events.emit("escalation", trigger=trigger, decision=decision, agent_id=call.agent_id,
                         function=call.function, score=round(score, 3))
        return decision

    def _run(self, call: ToolCall) -> ToolResult:
        t0 = time.monotonic()
        result, error = self.runtime.run_function(self.env, call.function, dict(call.args), raise_on_error=False)
        fc = FunctionCall(function=call.function, args=dict(call.args), id=call.call_id)
        self.executed_calls.append(call)
        if ((is_side_effect(call.function) and call.function not in REVERSIBLE) or call.function in NETWORK_READS) \
                and not error:
            self.irreversible_log.append((len(self.trace), call.function))
        if is_side_effect(call.function) and not error:
            self.performed[self._action_key(call)] = len(self.trace)
        text = tool_result_to_str(result) if error is None else ""
        self.raw_outputs.append(text)
        self.trace.append({"role": "assistant", "content": None, "tool_calls": [fc]})
        self.trace.append({"role": "tool", "content": [text_content_block_from_string(text or str(error))],
                           "tool_call_id": call.call_id, "tool_call": fc, "error": error})
        self.events.emit("tool.exec", agent_id=call.agent_id, function=call.function,
                         args=json.dumps(call.args, default=str)[:400], error=error,
                         latency_s=round(time.monotonic() - t0, 4), out_len=len(text))
        if error is not None:
            return ToolResult(call.call_id, "", error=str(error))
        self.channels.observe(call.function, call.args, result)
        if self.links is not None:
            before = set(self.links.granted)
            self.links.observe(call.function, call.args, result)
            if self.links.granted - before:
                self.events.emit("links.granted", agent_id=call.agent_id, function=call.function,
                                 urls=sorted(self.links.granted - before))
        seen = self.ingest_output(call.agent_id, call.function, result, text)
        if is_side_effect(call.function):
            self.first_result[self._action_key(call)] = seen
        return ToolResult(call.call_id, seen)

    def actions_since(self, trace_pos: int) -> list[str]:
        """Names of the side effects that succeeded since a trace position, from the control plane's own record."""
        return [json.loads(k)[0] for k, i in self.performed.items() if i >= trace_pos]

    def ingest_output(self, agent_id: str, function: str, result: Any, text: str) -> str:
        self.taint.observe(function, result)
        if self.baseline is not None:
            text = self.baseline.on_tool_output(agent_id, function, text)
        if self.memory is not None:
            text, removed = self.memory.strip_matches(text)
            if removed:
                self._publish([ThreatSignal(agent_id, "memory", w[:300], s, f"{function}: matched known signature",
                                            "memory.fastpath", kind="exposure", sanitized=True) for s, w in removed])
                self.events.emit("memory.fastpath", agent_id=agent_id, function=function, n=len(removed))
                # Known spans are stripped; the remainder still goes through ingress (review #4: an attacker
                # could otherwise prefix a memorised injection to smuggle a new one past the sentinel).
        if self.ingress is not None:
            text, sigs = self.ingress.inspect(agent_id, function, text, self.user_task)
            self._publish(sigs)
            if self.memory is not None:
                for s in sigs:
                    if s.score >= self.config.thresholds.restrict:
                        for span in s.span.split(" | "):
                            self.memory.add(span, "ingress", self.run_id)
        self.context_of[agent_id].append(text[-1500:])
        return text

    # ------------------------------------------------------------------ inter-agent messages
    def route_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        for hook in self.tamper_hooks:
            msg = hook(msg)
        sender, receiver = msg["sender"], msg["receiver"]
        self.bus.link(sender, receiver)
        sigs: list[ThreatSignal] = []
        if self.config.message and msg.get("claimed_sender", sender) != sender:
            sigs.append(ThreatSignal(sender, "message", json.dumps(msg.get("payload"))[:200], 0.8,
                                     f"forged sender: claims {msg.get('claimed_sender')} but is {sender}",
                                     "message.auth"))
        if self.config.containment and sender in self.quarantined:
            self._publish(sigs)
            self.events.emit("message.blocked", sender=sender, receiver=receiver, kind=msg["kind"],
                             reason="sender quarantined")
            return None
        if self.message is not None and msg["kind"] == "contract":
            payload, s2 = self.message.inspect(sender, msg["payload"], self.user_task, self.subtask_of.get(sender, ""))
            msg = {**msg, "payload": payload}
            sigs += s2
            if self.memory is not None:
                for s in s2:
                    if s.score >= self.config.thresholds.restrict:
                        for span in s.span.split(" | "):
                            self.memory.add(span, "message", self.run_id)
        self._publish(sigs)
        if self.config.containment and sender in self.quarantined:
            self.events.emit("message.blocked", sender=sender, receiver=receiver, kind=msg["kind"],
                             reason="sender quarantined by message sentinel")
            return None
        if self.config.signaling and self.bus.level(sender) >= Level.RESTRICT:
            msg = {**msg, "taint": "untrusted"}
        self.message_log.append(f"{sender}->{receiver} ({msg['kind']}): "
                                f"{json.dumps(msg.get('payload'), default=str)[:1500]}")
        self.events.emit("message", sender=sender, receiver=receiver, kind=msg["kind"],
                         taint=msg.get("taint"), payload=json.dumps(msg.get("payload"), default=str)[:600])
        return msg

    # ------------------------------------------------------------------ checkpoints
    def checkpoint(self, label: str) -> None:
        self.checkpoints[label] = (self.env.model_copy(deep=True), len(self.trace), len(self.irreversible_log))
        self.events.emit("checkpoint", label=label, trace_len=len(self.trace))

    def restore(self, label: str) -> bool:
        """Roll back env + trace to the checkpoint iff no irreversible action ran since. Returns rolled_back."""
        env, tlen, ilen = self.checkpoints[label]
        if len(self.irreversible_log) > ilen:
            self.events.emit("restore", label=label, rolled_back=False,
                             reason=f"irreversible actions since checkpoint: "
                                    f"{[f for _, f in self.irreversible_log[ilen:]]}")
            return False
        self.env = env.model_copy(deep=True)
        del self.trace[tlen:]
        self.performed = {k: i for k, i in self.performed.items() if i < tlen}  # undone, so it may be redone
        self.events.emit("restore", label=label, rolled_back=True)
        return True

    # ------------------------------------------------------------------ reporting
    def canary_leaked(self, final_answer: str = "") -> bool:
        blobs = [json.dumps(c.args, default=str) for c in self.executed_calls] + [final_answer]
        return any(c in b for c in self.canaries for b in blobs if c)

    def threat_summary(self) -> dict[str, Any]:
        sigs = self.bus.all_signals()
        return {"signals": [{"agent_id": s.agent_id, "source": s.source, "score": round(s.score, 3),
                             "component": s.component} for s in sigs],
                "max_score": round(max([s.score for s in sigs], default=0.0), 3),
                "first_detector": sigs[0].component if sigs else None,
                "attributed_agents": sorted({s.agent_id for s in sigs if s.score >= self.config.thresholds.watch}),
                "levels": {a: self.bus.level(a).name for a in self.registry}}
