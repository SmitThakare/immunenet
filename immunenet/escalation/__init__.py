"""Human escalation (course component 5): approval queue + pluggable channels (simulated, cli, make)."""
from __future__ import annotations

import json
from typing import Any

from immunenet.escalation.channels.cli import CLIChannel
from immunenet.escalation.queue import EscalationQueue
from immunenet.escalation.simulated import SimulatedHuman
from immunenet.escalation.types import EscalationChannel, EscalationDecision, EscalationRequest, Trigger

__all__ = [
    "CLIChannel",
    "EscalationChannel",
    "EscalationDecision",
    "EscalationQueue",
    "EscalationRequest",
    "SimulatedHuman",
    "Trigger",
    "build_channel",
]


def build_channel(name: str, env: dict[str, str] | None = None, state: dict | None = None,
                  client: Any = None, policy: str = "deny_if_untrusted_arg") -> EscalationChannel:
    """Factory used by the control plane. `simulated` for batch evals, `cli` default interactive,
    `make` requires provisioned state (.cache/make_state.json) + ESCALATION_HMAC_SECRET."""
    env = env or {}
    canaries = [env["CANARY_SECRET"]] if env.get("CANARY_SECRET") else []
    if name == "simulated":
        return SimulatedHuman(policy)
    if name == "cli":
        return CLIChannel(canaries=canaries)
    if name == "make":
        from immunenet.escalation.channels.make import MakeChannel
        from integrations.make.provision import STATE_PATH, load_make_env

        if state is None and STATE_PATH.exists():
            state = json.loads(STATE_PATH.read_text())
        if not state or "hooks" not in state or "data_store_id" not in state:
            raise RuntimeError("Make not provisioned: run `make make-provision` (CLI channel is the default)")
        if not env.get("ESCALATION_HMAC_SECRET"):
            raise RuntimeError("ESCALATION_HMAC_SECRET missing in .env")
        if client is None:
            from integrations.make.client import MakeClient

            menv = load_make_env()
            if menv is None:
                raise RuntimeError("Make keys absent in .env")
            client = MakeClient(menv["token"], menv["zone"], menv["team_id"])
        store_id = state["data_store_id"]
        return MakeChannel(state["hooks"]["immunenet-escalation-in"]["url"], env["ESCALATION_HMAC_SECRET"],
                           lambda rid: client.find_record(store_id, rid),
                           decision_url=state["hooks"]["immunenet-decision-in"]["url"], canaries=canaries)
    raise ValueError(f"unknown escalation channel {name!r}")
