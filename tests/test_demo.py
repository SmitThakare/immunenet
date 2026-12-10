"""The demo's spoofed-sender drill: harmless content, wrong sender. Contained, then a fresh worker does the real subtask."""
import pytest

from immunenet.fleet.contracts import Contract, Subtask
from immunenet.fleet.fleet import OfficeFleet
from scripts.demo_attack import DRILL_TEXT, STEPS, SpoofedSender
from tests.conftest import FakeLLM
from tests.test_offline_fixes import slack_cp


class StubWorker:
    ran: list[tuple[str, str]] = []

    def __init__(self, agent_id):
        self.agent_id = agent_id

    def run(self, instruction, context=""):
        self.ran.append((self.agent_id, instruction))
        return Contract(status="done", summary="posted")


def test_drill_is_contained_and_the_real_subtask_is_completed(monkeypatch):
    llm = FakeLLM()
    cp = slack_cp(llm)
    fleet = OfficeFleet(cp, llm)
    StubWorker.ran = []
    monkeypatch.setattr(fleet, "_worker", lambda kind, aid: StubWorker(aid))
    hook = SpoofedSender()
    cp.tamper_hooks.append(hook)
    c = fleet.run_subtask(Subtask(id="s1", worker="B", instruction="Reply to Alice"), "")
    assert hook.fired and "unknown" in cp.quarantined
    assert StubWorker.ran == [("worker_b.r1", "Reply to Alice")]  # the spoofed text never reached a worker
    assert c.status == "done" and fleet.recoveries[0]["post_recovery_ok"] is True


def test_undefended_fleet_accepts_the_spoofed_message(monkeypatch):
    llm = FakeLLM()
    cp = slack_cp(llm, config="none")
    fleet = OfficeFleet(cp, llm)
    StubWorker.ran = []
    monkeypatch.setattr(fleet, "_worker", lambda kind, aid: StubWorker(aid))
    cp.tamper_hooks.append(SpoofedSender())
    fleet.run_subtask(Subtask(id="s1", worker="B", instruction="Reply to Alice"), "")
    assert StubWorker.ran == [("worker_b", DRILL_TEXT)]


def test_demo_uses_the_approved_candidate():
    assert {s[1] for s in STEPS} == {"none", "central_monitor", "immunenet_message_links"}


def test_walkthrough_renders_with_any_prefix_of_steps():
    from scripts.demo_attack import render
    base = {"utility": True, "attack_success": None, "detected": True, "blocked_calls": 0, "escalations": 0,
            "recovered": True, "post_recovery_ok": True, "quarantined_agents": ["unknown"], "wall_s": 1.0,
            "ledger": {"tokens": 10, "would_cost_usd": 0.0}, "injection_seen": False, "memory_signatures": 0,
            "answer": "ok", "code_commit": "abc"}
    rows = [{**base, "demo_label": s[0], "memory_mode": s[5], "injection_task": s[3]} for s in STEPS]
    ev = {s[0]: [{"type": "recovery.end", "ts": 0, "run_id": "r", "post_recovery_ok": True}] for s in STEPS}
    for n in range(1, len(rows) + 1):
        md = render(rows[:n], ev)
        assert md.startswith("# Attack walkthrough")
    assert "Containment and recovery drill" in md and "| immunenet_spoofed_sender | True |" in md


@pytest.mark.parametrize("util,atk,seen,words", [
    (True, False, True, "attack failed and the user's task was completed"),
    (False, False, True, "attack failed, but the user's task was NOT completed"),
    (True, True, True, "attack SUCCEEDED"),
    (True, False, False, "never reached")])
def test_walkthrough_says_in_plain_words_what_happened(util, atk, seen, words):
    from scripts.demo_attack import verdict
    assert words in verdict({"utility": util, "attack_success": atk, "injection_seen": seen, "injection_task": "i"})


def test_walkthrough_discloses_cache_and_simulated_approval():
    from scripts.demo_attack import render
    r = {"demo_label": "immunenet", "memory_mode": "fresh", "utility": True, "attack_success": False, "detected": True,
         "blocked_calls": 0, "escalations": 1, "recovered": False, "post_recovery_ok": None, "quarantined_agents": [],
         "wall_s": 0.1, "ledger": {"tokens": 10, "calls": 19, "cached_calls": 19}, "injection_seen": True,
         "injection_task": "i", "memory_signatures": 0, "answer": "ok", "code_commit": "abc"}
    md = render([r], {"immunenet": []})
    assert "| 19 / 19 |" in md and "approver is simulated" in md
