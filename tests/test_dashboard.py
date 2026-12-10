"""The dashboard groups runs by evaluation, so first results, reruns and the demo are never mixed."""
import json

import scripts.build_dashboard as d


def test_groups_and_shows_errors_cache_and_false_alarms(tmp_path, monkeypatch):
    monkeypatch.setattr(d, "ROOT", tmp_path)
    r = {"run_id": "x", "config": "immunenet_message_links", "suite": "slack", "user_task": "user_task_8", "case_id": "c<1>",
         "injection_task": None, "attack": None, "utility": False, "attack_success": None, "detected": True,
         "blocked_calls": 1, "ledger": {"calls": 30, "cached_calls": 16, "tokens": 5}, "error": "boom", "answer": "a",
         "code_commit": "abc1234"}
    for name in ("team_cases_v1", "team_cases_post_fix"):
        (tmp_path / f"{name}.jsonl").write_text(json.dumps(r) + "\n")
    page = d.build([str(tmp_path / "team_cases_v1.jsonl"), str(tmp_path / "team_cases_post_fix.jsonl")])
    assert page.index("Team cases: first runs") < page.index("regression evidence")
    assert "16/30" in page and "boom" in page and "abc1234" in page and "false alarm" in page
    assert "c<1>" not in page and "c&lt;1&gt;" in page


def test_default_files_include_the_team_cases():
    assert any("team_cases_v1" in n for n in d.GROUPS) and any("sweep_e2e_v1" in n for n in d.GROUPS)
