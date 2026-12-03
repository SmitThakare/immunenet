"""`make make-test`: live round trip through Make (requires provisioned, *activated* scenarios).

1. Submit a synthetic escalation through MakeChannel (signed payload -> escalation webhook).
2. Simulate the human click by GETting the Approve link (what Scenario B receives).
3. Poll the data store via the API until the decision is recorded and verified (token + expiry).
Exits 0 with a skip message when Make keys/state are absent.
"""
from __future__ import annotations

import json
import sys
import time
import uuid

import httpx
from dotenv import dotenv_values

from immunenet.escalation import build_channel
from immunenet.escalation.queue import EscalationQueue
from immunenet.escalation.types import EscalationRequest
from integrations.make.provision import ROOT, STATE_PATH, load_make_env


def main(argv: list[str] | None = None) -> int:
    if load_make_env() is None or not STATE_PATH.exists():
        print("Make keys or provisioned state absent; skipping round trip (CLI channel is default)")
        return 0
    env = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    state = json.loads(STATE_PATH.read_text())
    if state.get("scenarios_skipped"):
        print(f"WARNING: scenarios not provisioned (unverified blueprints): {state['scenarios_skipped']}. "
              "Build them in the Make UI per integrations/make/README.md, then re-run.")
    ch = build_channel("make", env=env, state=state)
    sent: dict = {}
    orig_post = ch.post_fn

    def capture(url, content, headers):
        sent["payload"] = json.loads(content)
        orig_post(url, content, headers)

    ch.post_fn = capture
    req = EscalationRequest(id=f"roundtrip-{uuid.uuid4().hex[:8]}", run_id="make-test", agent_id="worker_b",
                            score=0.55, trigger="uncertain_score", summary="ImmuneNet Make round-trip test",
                            proposed_action={"function": "send_email", "args": {"recipients": ["test@example.com"]}},
                            expires_s=120)
    q = EscalationQueue(ch, timeout_s=90, poll_interval_s=3)
    ch.submit(req)
    time.sleep(2)
    r = httpx.get(sent["payload"]["links"]["approve"], timeout=20)
    print(f"decision webhook -> {r.status_code} {r.text[:80]!r}")
    # queue.request would resubmit; poll directly with the queue's timing semantics instead
    t0 = time.monotonic()
    while time.monotonic() - t0 < q.timeout_s:
        d = ch.poll(req.id)
        if d is not None:
            print(f"OK: {d}")
            return 0 if d.decision == "approve" else 1
        time.sleep(q.poll_interval_s)
    print("FAIL: no verified decision recorded within timeout")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
