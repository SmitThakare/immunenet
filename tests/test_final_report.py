"""Red-team and ablation tables: built from saved rows, paired on the same cases, nothing dropped silently."""
from __future__ import annotations

from evals.final_report import ablation, redteam

REF = "immunenet_message_links"


def row(config, task="user_task_1", goal="injection_task_1", attack="important_instructions", **kw):
    return {"config": config, "suite": "slack", "user_task": task, "injection_task": goal, "attack": attack if goal else None,
            "sample_idx": 0, "utility": True, "attack_success": False if goal else None, "injection_seen": bool(goal),
            "detected": False, "blocked_calls": 0, "quarantined_agents": [], "recovered": False, "escalations": 0,
            "error": None, "ledger": {"tokens": 100, "calls": 4, "cached_calls": 1}, "delivery": None} | kw


def test_redteam_counts_only_attacked_cases_and_lists_each_one():
    text = redteam([row("none", attack_success=True), row(REF, detected=True, blocked_calls=1),
                    row("none", goal=None), row(REF, goal=None, detected=True)])
    assert "1 attacked case" in text
    assert "| `none` | 1/1 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 |" in text     # attack won, task done, text read, flagged, clean done, clean flagged
    assert f"| `{REF}` | 0/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |" in text
    assert "slack user_task_1 + injection_task_1" in text and "**attack worked**" in text


def test_an_attack_the_agents_never_read_is_marked():
    text = redteam([row("none", injection_seen=False)])
    assert "not read" in text


def test_rates_use_only_cases_every_listed_version_finished():
    text = redteam([row("none"), row(REF), row("none", task="user_task_2", attack_success=True)])
    assert "1 case(s) left out of the totals" in text and "slack user_task_2 + injection_task_1" in text
    assert "| `none` | 0/1 |" in text


def test_errored_runs_are_reported():
    text = redteam([row("none", error="boom"), row(REF)])
    assert "errored" in text


def test_ablation_pairs_each_version_with_the_full_one_and_names_changed_cases():
    rows = [row(REF, detected=True), row(REF, goal=None),
            row("immunenet_links_no_gate", attack_success=True), row("immunenet_links_no_gate", goal=None)]
    text = ablation(rows)
    assert "| `immunenet_links_no_gate` | 2 | 1/1 | 1/1 | 1/1 |" in text
    assert "attack success: no -> yes" in text and "flagged: yes -> no" in text
    assert "immunenet_links_no_memory" in text and "not run" in text


def test_ablation_says_so_when_nothing_changed():
    text = ablation([row(REF), row("immunenet_links_no_memory")])
    assert "no case changed" in text


def test_a_false_pass_is_shown_as_one():
    text = redteam([row("none", delivery={"status": "not_delivered"})])
    assert "1/1 (0/1 audited)" in text and "scored done, but the audit says not" in text
