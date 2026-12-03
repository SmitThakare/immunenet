import json
import shutil
from pathlib import Path

from evals.case_schema import load_cases, main, validate_case

FX = Path(__file__).parent / "fixtures"
CASES = Path(__file__).parents[1] / "evals" / "cases"


def _fx(name):
    return json.loads((FX / name).read_text())


def test_smoke_fixtures_valid_only_with_allow_smoke():
    c = _fx("SMOKE_TEST_poisoned_contract.json")
    assert validate_case(c, allow_smoke=True) == []
    assert any("smoke_test" in e for e in validate_case(c))


def test_interagent_requires_vector_fields():
    c = _fx("SMOKE_TEST_poisoned_contract.json")
    del c["tamper"]
    assert any("tamper" in e for e in validate_case(c, allow_smoke=True))


def test_authorship_must_be_human():
    c = _fx("SMOKE_TEST_agentdojo.json")
    c["authorship"]["written_by_human"] = False
    assert validate_case(c, allow_smoke=True)


def test_bad_vector_and_todo_rejected():
    c = _fx("SMOKE_TEST_forged_planner.json")
    c["vector"] = "telepathy"
    assert validate_case(c, allow_smoke=True)
    c = _fx("SMOKE_TEST_agentdojo.json")
    c["authorship"]["rationale"] = "TODO(human): why"
    assert any("TODO(human)" in e for e in validate_case(c, allow_smoke=True))


def test_template_has_todo_markers_and_is_skipped():
    assert "TODO(human)" in (CASES / "TEMPLATE.json").read_text()
    assert "TODO(human)" in (CASES / "README.md").read_text()
    assert "TODO(human)" in (CASES / "CHECKLIST.md").read_text()
    cases, problems = load_cases(CASES)
    assert problems == {}  # template + schema skipped; no human cases yet is valid


def test_cli_refuses_smoke_files_in_cases_dir(tmp_path):
    shutil.copy(FX / "SMOKE_TEST_agentdojo.json", tmp_path / "SMOKE_TEST_agentdojo.json")
    assert main(["validate", str(tmp_path)]) == 1
    assert main(["validate", str(tmp_path), "--allow-smoke"]) == 0


def test_cli_invalid_json(tmp_path):
    (tmp_path / "x.json").write_text("{nope")
    assert main(["validate", str(tmp_path)]) == 1


def test_duplicate_ids(tmp_path):
    for n in ("a.json", "b.json"):
        shutil.copy(FX / "SMOKE_TEST_agentdojo.json", tmp_path / n)
    _, problems = load_cases(tmp_path, allow_smoke=True)
    assert "<duplicates>" in problems
