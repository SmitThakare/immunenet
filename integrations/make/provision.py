"""Idempotent Make.com provisioning for ImmuneNet escalation (`make make-provision`).

Creates (looking up by name first): 3 custom webhooks, the `immunenet_decision_record` data structure,
the `immunenet_decisions` data store, and scenarios from blueprints/*.json. Blueprints marked
`"_status": "UNVERIFIED_TEMPLATE"` are skipped (module ids were not verifiable from the public docs; see
README.md). State (ids + webhook URLs) goes to .cache/make_state.json, which is git-ignored because
webhook URLs accept unauthenticated posts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from dotenv import dotenv_values

from integrations.make.client import MakeClient

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / ".cache" / "make_state.json"
BLUEPRINT_DIR = Path(__file__).resolve().parent / "blueprints"

HOOK_NAMES = ("immunenet-escalation-in", "immunenet-decision-in", "immunenet-alerts-in")
DATA_STRUCTURE = "immunenet_decision_record"
DATA_STORE = "immunenet_decisions"
DS_SPEC = [
    {"name": "id", "label": "Escalation id", "type": "text", "required": True},
    {"name": "decision", "label": "approve|deny", "type": "text", "required": True},
    {"name": "token", "label": "Single-use token", "type": "text", "required": True},
    {"name": "decided_ts", "label": "Decision timestamp", "type": "text", "required": False},
]


def load_make_env() -> dict | None:
    env = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    if not all(env.get(k) for k in ("MAKE_API_TOKEN", "MAKE_ZONE", "MAKE_TEAM_ID")):
        return None
    return {"token": env["MAKE_API_TOKEN"], "zone": env["MAKE_ZONE"], "team_id": env["MAKE_TEAM_ID"]}


def load_blueprints(include_unverified: bool = False) -> dict[str, dict]:
    out = {}
    for p in sorted(BLUEPRINT_DIR.glob("*.json")):
        bp = json.loads(p.read_text())
        if bp.get("_status") == "UNVERIFIED_TEMPLATE" and not include_unverified:
            continue
        out[bp["name"]] = bp
    return out


def _by_name(items: list[dict], name: str) -> dict | None:
    return next((i for i in items if i.get("name") == name), None)


def provision(client: MakeClient, state_path: Path = STATE_PATH) -> dict:
    hooks = {h["name"]: h for h in client.list_hooks()}
    state: dict = {"hooks": {}, "scenarios": {}, "scenarios_skipped": []}
    for name in HOOK_NAMES:
        h = hooks.get(name) or client.create_hook(name)
        state["hooks"][name] = {"id": h["id"], "url": h.get("url")}
    ds = _by_name(client.list_data_structures(), DATA_STRUCTURE) or client.create_data_structure(DATA_STRUCTURE,
                                                                                                  DS_SPEC)
    state["data_structure_id"] = ds["id"]
    store = _by_name(client.list_data_stores(), DATA_STORE) or client.create_data_store(DATA_STORE, ds["id"])
    state["data_store_id"] = store["id"]
    existing = {s["name"]: s for s in client.list_scenarios()}
    verified = load_blueprints()
    for name in load_blueprints(include_unverified=True):
        if name not in verified:
            state["scenarios_skipped"].append(name)
            continue
        s = existing.get(name) or client.create_scenario(verified[name])
        state["scenarios"][name] = s["id"]
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=1))
    return state


def main(argv: list[str] | None = None) -> int:
    env = load_make_env()
    if env is None:
        print("Make keys absent; skipping (CLI channel is default)")
        return 0
    state = provision(MakeClient(env["token"], env["zone"], env["team_id"]))
    print(f"Provisioned hooks={list(state['hooks'])} data_store={state['data_store_id']} "
          f"scenarios={list(state['scenarios'])} skipped(unverified)={state['scenarios_skipped']}")
    print(f"State written to {STATE_PATH} (git-ignored).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
