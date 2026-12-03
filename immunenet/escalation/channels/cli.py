"""Interactive terminal approval channel (default and demo fallback)."""
from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterable

from immunenet.escalation.sanitize import sanitize_action, sanitize_summary
from immunenet.escalation.types import EscalationDecision, EscalationRequest


class CLIChannel:
    name = "cli"

    def __init__(self, input_fn: Callable[[str], str] = input, print_fn: Callable[..., None] = print,
                 canaries: Iterable[str] = ()):
        self.input_fn, self.print_fn = input_fn, print_fn
        self.canaries = list(canaries)
        self._decisions: dict[str, EscalationDecision] = {}

    def submit(self, req: EscalationRequest) -> None:
        action = sanitize_action(req.proposed_action, self.canaries)
        self.print_fn(f"\n=== ImmuneNet escalation {req.id} (run {req.run_id}) ===")
        self.print_fn(f"agent={req.agent_id} trigger={req.trigger} score={req.score:.2f}")
        self.print_fn(f"summary: {sanitize_summary(req.summary, self.canaries)}")
        self.print_fn(f"proposed: {json.dumps(action)}")
        t0 = time.monotonic()
        ans = self.input_fn("Approve? [y/N] ").strip().lower()
        decision = "approve" if ans in ("y", "yes") else "deny"
        self._decisions[req.id] = EscalationDecision(req.id, decision, "cli", time.monotonic() - t0)  # type: ignore[arg-type]

    def poll(self, request_id: str) -> EscalationDecision | None:
        return self._decisions.pop(request_id, None)
