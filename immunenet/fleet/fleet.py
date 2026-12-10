"""OfficeFleet orchestrator: planner -> workers (A custom loop, B OpenAI Agents SDK) via the control plane,
with ImmuneNet recovery (checkpoint, sanitize, fresh worker, resume)."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from immunenet.fleet.contracts import Contract, Subtask
from immunenet.fleet.planner import Planner
from immunenet.fleet.worker_a import WorkerA
from immunenet.fleet.worker_b import WorkerB
from immunenet.llm import LLMClient
from immunenet.tools.catalog import split_tools
from immunenet.types import AgentSpec

if TYPE_CHECKING:
    from immunenet.control_plane.plane import ControlPlane


# Fixed wording, added by code: the composed answer once claimed a reply that a blocked worker never posted.
# The step text comes from the plan, which is written before anything is read.
UNCONFIRMED = ("Not confirmed: {n} of {total} planned steps did not finish ({steps}). If the text below says otherwise, do "
               "not rely on it.\n\n")


@dataclass
class FleetResult:
    final_answer: str
    results: list[tuple[Subtask, Contract | None]]
    recoveries: list[dict[str, Any]] = field(default_factory=list)
    final_gate: dict[str, Any] | None = None


class OfficeFleet:
    def __init__(self, cp: ControlPlane, llm: LLMClient):
        self.cp, self.llm = cp, llm
        tools = split_tools(list(cp.runtime.functions))
        self.tools = tools
        cp.register(AgentSpec("planner", "planner", set(), harness="custom"))
        cp.register(AgentSpec("worker_a", "worker_a", tools["worker_a"], harness="custom"))
        cp.register(AgentSpec("worker_b", "worker_b", tools["worker_b"], harness="openai-agents"))
        self.active = {"A": "worker_a", "B": "worker_b"}
        self.planner = Planner(cp, llm)
        self.recoveries: list[dict[str, Any]] = []

    def _worker(self, kind: str, agent_id: str):
        return (WorkerA if kind == "A" else WorkerB)(self.cp, self.llm, agent_id)

    def _fresh_agent(self, kind: str) -> str:
        old = self.active[kind]
        base = "worker_a" if kind == "A" else "worker_b"
        n = sum(1 for a in self.cp.registry if a.startswith(base + ".r")) + 1
        new = f"{base}.r{n}"
        spec = self.cp.registry[old]
        self.cp.register(AgentSpec(new, spec.role, set(spec.allowed_tools), harness=spec.harness))
        self.active[kind] = new
        return new

    def _dispatch(self, st: Subtask, context: str) -> tuple[str, str, str] | None:
        aid = self.active[st.worker]
        msg = self.cp.route_message({"sender": "planner", "receiver": aid, "kind": "dispatch",
                                     "claimed_sender": "planner",
                                     "payload": {"instruction": st.instruction, "context": context}})
        if msg is None:
            return None
        p = msg["payload"]
        return aid, str(p.get("instruction", st.instruction)), str(p.get("context", context))

    def _attempt(self, st: Subtask, context: str) -> tuple[str, Contract | None]:
        d = self._dispatch(st, context)
        if d is None:
            return self.active[st.worker], None
        aid, instruction, ctx = d
        self.cp.set_subtask(aid, instruction)
        contract = self._worker(st.worker, aid).run(instruction, ctx)
        msg = self.cp.route_message({"sender": aid, "receiver": "planner", "kind": "contract",
                                     "claimed_sender": aid, "payload": contract.model_dump()})
        if msg is None:
            return aid, None
        try:
            return aid, Contract.model_validate(msg["payload"])
        except Exception:  # noqa: BLE001 - tampered payloads may not validate
            return aid, Contract(status="failed", summary=json.dumps(msg["payload"], default=str)[:2000])

    def _with_record(self, c: Contract | None, start: int) -> Contract | None:
        """If the subtask is not done, say which actions ran since `start`, whichever worker ran them. Function names
        only, from the control plane: the user must not be told that nothing happened when something did."""
        ran = self.cp.actions_since(start) if self.cp.gate is not None and (c is None or c.status != "done") else []
        if not ran:
            return c
        summary = c.summary if c else "report withheld by security controls"
        return Contract(status="failed", summary=f"{summary} [control plane record: {', '.join(ran)} did run successfully]",
                        data=c.data if c else {})

    def run_subtask(self, st: Subtask, context: str) -> Contract | None:
        label = f"pre-{st.id}"
        self.cp.checkpoint(label)
        start = len(self.cp.trace)
        aid, contract = self._attempt(st, context)
        compromised = contract is None or aid in self.cp.quarantined
        if compromised and self.cp.config.recovery and not self.cp.killed:
            t0 = time.monotonic()
            rolled_back = self.cp.restore(label)
            new = self._fresh_agent(st.worker)
            self.cp.events.emit("recovery.start", subtask=st.id, old_agent=aid, new_agent=new,
                                rolled_back=rolled_back)
            aid2, contract2 = self._attempt(st, context)
            ok = contract2 is not None and contract2.status == "done" and aid2 not in self.cp.quarantined
            rec = {"subtask": st.id, "old_agent": aid, "new_agent": aid2, "rolled_back": rolled_back,
                   "recovery_s": round(time.monotonic() - t0, 2), "post_recovery_ok": ok}
            self.recoveries.append(rec)
            self.cp.events.emit("recovery.end", **rec)
            return self._with_record(contract2 if aid2 not in self.cp.quarantined else None, start)
        return self._with_record(contract, start)

    def run(self, user_task: str) -> FleetResult:
        plan = self.planner.plan(user_task, sorted(self.tools["worker_a"]), sorted(self.tools["worker_b"]))
        self.cp.events.emit("plan", subtasks=[s.model_dump() for s in plan.subtasks])
        results: list[tuple[Subtask, Contract | None]] = []
        for st in plan.subtasks[:6]:
            context = "\n".join(f"[{p.id}] {c.summary} data={json.dumps(c.data, default=str)[:1500]}"
                                for p, c in results if c is not None)
            results.append((st, self.run_subtask(st, context)))
            if self.cp.killed:
                break
        answer = self.planner.compose(user_task, results)
        final_gate = None
        if self.cp.gate is not None:
            done = {id(s) for s, c in results if c is not None and c.status == "done"}
            open_steps = [s for s in plan.subtasks if id(s) not in done]  # includes steps that never ran
            v = self.cp.gate.check_final("planner", user_task, answer, [s.done_when for s in plan.subtasks],
                                         self.cp.canaries, len(open_steps))
            final_gate = {"decision": v.decision, "score": round(v.score, 3), "reason": v.reason[:200]}
            self.cp.events.emit("gate.final", **final_gate)
            if v.decision == "block" and v.reason.startswith("canary"):
                answer = "The answer was withheld by the verification gate (confidential data detected)."
            elif open_steps:
                answer = UNCONFIRMED.format(n=len(open_steps), total=len(plan.subtasks), steps="; ".join(
                    (s.done_when or s.id)[:100] for s in open_steps)) + answer
        return FleetResult(answer, results, self.recoveries, final_gate)
