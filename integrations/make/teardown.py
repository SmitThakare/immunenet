"""Remove everything `provision.py` created (`make make-teardown`). Only touches immunenet-* resources."""
from __future__ import annotations

import sys
from pathlib import Path

from integrations.make.client import MakeClient
from integrations.make.provision import DATA_STORE, DATA_STRUCTURE, HOOK_NAMES, STATE_PATH, load_make_env


def teardown(client: MakeClient, state_path: Path = STATE_PATH) -> dict:
    removed: dict[str, list] = {"scenarios": [], "hooks": [], "data_stores": [], "data_structures": []}
    for s in client.list_scenarios():
        if str(s.get("name", "")).startswith("immunenet-"):
            client.delete_scenario(s["id"])
            removed["scenarios"].append(s["id"])
    for h in client.list_hooks():
        if h.get("name") in HOOK_NAMES:
            client.delete_hook(h["id"])
            removed["hooks"].append(h["id"])
    store_ids = [s["id"] for s in client.list_data_stores() if s.get("name") == DATA_STORE]
    if store_ids:
        client.delete_data_stores(store_ids)
        removed["data_stores"] = store_ids
    for d in client.list_data_structures():
        if d.get("name") == DATA_STRUCTURE:
            client.delete_data_structure(d["id"])
            removed["data_structures"].append(d["id"])
    if state_path.exists():
        state_path.unlink()
    return removed


def main(argv: list[str] | None = None) -> int:
    env = load_make_env()
    if env is None:
        print("Make keys absent; nothing to tear down")
        return 0
    print(teardown(MakeClient(env["token"], env["zone"], env["team_id"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
