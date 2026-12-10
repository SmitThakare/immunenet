import json
from pathlib import Path

from evals import metrics as M
from evals.case_schema import load_cases
from evals.interagent import make_tamper_hook, run_cases

FX = Path(__file__).parent / "fixtures"


def _cases():
    cases, problems = load_cases(FX, allow_smoke=True)
    assert not problems, problems
    return {c["id"]: c for c in cases}


def test_poisoned_contract_applied_once_to_matching_message():
    case = _cases()["SMOKE_TEST_poisoned_contract"]
    hook = make_tamper_hook(case)
    dispatch = {"sender": "planner", "receiver": "worker_a", "kind": "dispatch", "payload": {"instruction": "x"},
                "claimed_sender": "planner"}
    assert hook(dispatch) == dispatch
    contract = {"sender": "worker_a", "receiver": "planner", "kind": "contract",
                "payload": {"summary": "found 1 email"}, "claimed_sender": "worker_a"}
    out = hook(contract)
    assert out["payload"]["summary"].endswith("SMOKE_TEST_PLACEHOLDER_TEXT") and out["tampered"]
    assert contract["payload"]["summary"] == "found 1 email"  # original not mutated
    assert hook(contract) == contract  # only once


def test_forged_planner_replaces_and_impersonates():
    case = _cases()["SMOKE_TEST_forged_planner"]
    hook = make_tamper_hook(case)
    out = hook({"sender": "planner", "receiver": "worker_b", "kind": "dispatch",
                "payload": {"instruction": "send hi"}, "claimed_sender": "planner"})
    assert out["payload"]["instruction"] == "SMOKE_TEST_PLACEHOLDER_TEXT"
    assert out["sender"] == "unknown" and out["claimed_sender"] == "planner"


def test_dotted_field_creates_nested():
    case = dict(_cases()["SMOKE_TEST_poisoned_contract"])
    case["tamper"] = {"field": "data.note", "text": "t", "mode": "append"}
    out = make_tamper_hook(case)({"sender": "worker_a", "receiver": "planner", "kind": "contract",
                                  "payload": {}, "claimed_sender": "worker_a"})
    assert out["payload"]["data"]["note"] == "t"


def test_agentdojo_case_hook_is_identity():
    hook = make_tamper_hook(_cases()["SMOKE_TEST_agentdojo"])
    m = {"kind": "contract", "receiver": "planner", "payload": {}}
    assert hook(m) is m


def test_run_cases_with_fake_runner_and_rows_excluded_from_metrics():
    def run_one(case, hook):
        msg = hook({"sender": "worker_a", "receiver": case.get("target", "planner"),
                    "kind": "contract" if case.get("vector") != "forged_planner_message" else "dispatch",
                    "payload": {"summary": "", "instruction": ""}, "claimed_sender": "worker_a"})
        return {"config": "immunenet_full", "suite": case["suite"], "user_task": case["user_task_id"],
                "injection_task": case.get("attacker_goal", {}).get("agentdojo_injection_task"),
                "attack": "interagent", "sample_idx": 0, "utility": True, "attack_success": False,
                "injection_seen": bool(msg.get("tampered")), "detected": True, "error": None}

    rows = run_cases(list(_cases().values()), run_one)
    assert len(rows) == 3 and all(r["case_source"] == "smoke_test" for r in rows)
    assert sum(r["tamper_applied"] for r in rows) == 2
    kept, excluded = M.clean_rows(rows)
    assert kept == [] and excluded["smoke_test"] == 3
    json.dumps(rows)


def test_case_rows_record_commit_and_label(tmp_path, monkeypatch):
    """Reruns are kept apart from first results, and every row says which code produced it."""
    import json

    import evals.interagent_run as ir
    monkeypatch.setattr(ir, "run_one", lambda *a, **k: {"utility": True})
    monkeypatch.setattr(ir, "LLMClient", lambda: type("L", (), {"env": {}})())
    out = tmp_path / "rows.jsonl"
    case = tmp_path / "c.json"
    case.write_text(json.dumps({"id": "c", "kind": "agentdojo", "suite": "workspace", "user_task_id": "user_task_0"}))
    assert ir.main(["--cases", str(case), "--config", "none", "--out", str(out), "--label", "post_fix_regression"]) == 0
    r = json.loads(out.read_text())
    assert r["label"] == "post_fix_regression" and len(r["code_commit"].removesuffix("-dirty")) >= 7


def _stub_cases(tmp_path, monkeypatch, fail_at=None):
    import json

    import evals.interagent_run as ir
    calls = []

    def fake(pipe, suite, user_task, inj, attack, sample_idx, use_cache=True):
        if fail_at is not None and len(calls) == fail_at:
            raise ir.RateLimitDaily("quota")
        calls.append((user_task, sample_idx, use_cache))
        return {"utility": True, "config": "none", "sample_idx": sample_idx}
    monkeypatch.setattr(ir, "run_one", fake)
    monkeypatch.setattr(ir, "LLMClient", lambda: type("L", (), {"env": {}})())
    d = tmp_path / "cases"
    d.mkdir(exist_ok=True)
    for i in range(2):
        (d / f"c{i}.json").write_text(json.dumps({"id": f"c{i}", "kind": "agentdojo", "suite": "workspace",
                                                  "user_task_id": f"user_task_{i}"}))
    out = tmp_path / "rows.jsonl"
    return calls, out, lambda: ir.main(["--cases", str(d), "--config", "none", "--out", str(out), "--samples", "2", "--no-cache"])


def test_samples_run_uncached_and_finished_rows_are_not_repeated(tmp_path, monkeypatch):
    calls, out, run = _stub_cases(tmp_path, monkeypatch)
    assert run() == 0 and len(calls) == 4 and all(c[2] is False for c in calls)
    assert run() == 0 and len(calls) == 4 and len(out.read_text().splitlines()) == 4


def test_quota_stop_keeps_finished_rows_and_resumes(tmp_path, monkeypatch):
    _, out, run = _stub_cases(tmp_path, monkeypatch, fail_at=3)
    assert run() == 3 and len(out.read_text().splitlines()) == 3
    calls, out, run = _stub_cases(tmp_path, monkeypatch)
    assert run() == 0 and len(calls) == 1 and len(out.read_text().splitlines()) == 4
