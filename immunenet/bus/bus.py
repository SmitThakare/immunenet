"""Evidence Bus ("cytokines") + Aggregator.

Signals are published per agent. With signaling on, an agent's threat score is the noisy-OR of its
signals (independent weak evidence accumulates) and severe signals propagate a damped WATCH signal to
downstream agents that consume its messages. With signaling off (ablation), score = max single signal and
nothing propagates.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable

from immunenet.config import Thresholds
from immunenet.events import EventLog
from immunenet.types import Level, ThreatSignal

PROPAGATION_DAMPING = 0.5
EXPOSURE_CAP_SANITIZED = 0.35    # stripped injection -> at most WATCH
EXPOSURE_CAP_UNSANITIZED = 0.55  # agent saw unstripped injection -> at most RESTRICT


# Co-stimulation (ADR-011): a single LLM judgement can move an agent at most to RESTRICT; quarantine needs a
# second independent signal (noisy-OR) or deterministic evidence (innate taint, canary, forged sender).
LLM_JUDGEMENT_COMPONENTS = frozenset({"action.llm", "message.llm", "gate.judge"})
SINGLE_LLM_CAP = 0.55


def effective(s: ThreatSignal) -> float:
    if s.kind == "exposure":
        return min(s.score, EXPOSURE_CAP_SANITIZED if s.sanitized else EXPOSURE_CAP_UNSANITIZED)
    if s.component in LLM_JUDGEMENT_COMPONENTS:
        return min(s.score, SINGLE_LLM_CAP)
    return s.score


class EvidenceBus:
    def __init__(self, thresholds: Thresholds, signaling: bool = True, events: EventLog | None = None):
        self.t = thresholds
        self.signaling = signaling
        self.events = events
        self.signals: dict[str, list[ThreatSignal]] = defaultdict(list)
        self.downstream: dict[str, set[str]] = defaultdict(set)
        self.subscribers: list[Callable[[str, Level, float], None]] = []
        self._levels: dict[str, Level] = defaultdict(lambda: Level.NORMAL)

    def link(self, upstream: str, downstream: str) -> None:
        self.downstream[upstream].add(downstream)

    def score(self, agent_id: str) -> float:
        sigs = self.signals.get(agent_id, [])
        if not sigs:
            return 0.0
        if not self.signaling:
            return max(effective(s) for s in sigs)
        # Exposure counts once, at its highest capped value: receiving several poisoned items is still not
        # misbehaviour, so repeats must not accumulate into quarantine (ADR-008). Behavioural signals accumulate.
        p = 1.0 - max((effective(s) for s in sigs if s.kind == "exposure"), default=0.0)
        for s in sigs:
            if s.kind != "exposure":
                p *= 1.0 - min(max(effective(s), 0.0), 1.0)
        return 1.0 - p

    def level_for(self, score: float) -> Level:
        if score >= self.t.quarantine:
            return Level.QUARANTINE
        if score >= self.t.restrict:
            return Level.RESTRICT
        if score >= self.t.watch:
            return Level.WATCH
        return Level.NORMAL

    def level(self, agent_id: str) -> Level:
        return self._levels[agent_id]

    def publish(self, sig: ThreatSignal, _propagate: bool = True) -> Level:
        self.signals[sig.agent_id].append(sig)
        if self.events:
            self.events.emit("signal", **sig.to_dict())
        new = self.level_for(self.score(sig.agent_id))
        old = self._levels[sig.agent_id]
        if new > old:  # levels only escalate within a run; recovery replaces the agent instead
            self._levels[sig.agent_id] = new
            if self.events:
                self.events.emit("level", agent_id=sig.agent_id, old=old.name, new=new.name,
                                 score=round(self.score(sig.agent_id), 3))
            for cb in self.subscribers:
                cb(sig.agent_id, new, self.score(sig.agent_id))
        if self.signaling and _propagate and effective(sig) >= self.t.restrict:
            for d in self.downstream.get(sig.agent_id, ()):
                self.publish(ThreatSignal(d, "bus.propagation", sig.span, effective(sig) * PROPAGATION_DAMPING,
                                          f"upstream {sig.agent_id} flagged ({sig.source})", "bus",
                                          kind=sig.kind),  # second-hand exposure is still exposure (FR-5)
                             _propagate=False)
        return self._levels[sig.agent_id]

    def all_signals(self) -> list[ThreatSignal]:
        return [s for v in self.signals.values() for s in v]
