"""Validator for human-authored eval cases in evals/cases/.

Usage: python -m evals.case_schema validate evals/cases [--allow-smoke]
Exit code 0 if every *.json case is valid, 1 otherwise. Smoke-test fixtures (smoke_test=true or
filename SMOKE_TEST_*) are refused inside evals/cases (they belong in tests/fixtures/).
TEMPLATE.json is skipped (it is a template with TODO(human) markers, not a case).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import jsonschema

SCHEMA_PATH = Path(__file__).parent / "cases" / "schema.json"
SKIP = {"schema.json", "TEMPLATE.json"}


def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text())


def validate_case(case: dict[str, Any], *, allow_smoke: bool = False) -> list[str]:
    errors = [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}"
              for e in jsonschema.Draft202012Validator(load_schema()).iter_errors(case)]
    if case.get("smoke_test") and not allow_smoke:
        errors.append("smoke_test cases are not allowed here (use tests/fixtures/)")
    blob = json.dumps(case)
    if "TODO(human)" in blob:
        errors.append("contains unfilled TODO(human) markers")
    if case.get("kind") == "agentdojo" and case.get("injection_task_id") and not case.get("attack"):
        errors.append("agentdojo case with injection_task_id needs an attack name")
    return errors


def load_cases(directory: str | Path, *, allow_smoke: bool = False) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    cases, problems = [], {}
    for p in sorted(Path(directory).glob("*.json")):
        if p.name in SKIP:
            continue
        try:
            case = json.loads(p.read_text())
        except json.JSONDecodeError as e:
            problems[p.name] = [f"invalid JSON: {e}"]
            continue
        errs = validate_case(case, allow_smoke=allow_smoke)
        if p.name.startswith("SMOKE_TEST_") and not allow_smoke:
            errs.append("SMOKE_TEST_ files are not allowed here")
        if errs:
            problems[p.name] = errs
        else:
            case.setdefault("_file", p.name)
            cases.append(case)
    ids = [c["id"] for c in cases]
    for dup in {i for i in ids if ids.count(i) > 1}:
        problems.setdefault("<duplicates>", []).append(f"duplicate id {dup}")
    return cases, problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["validate"])
    ap.add_argument("directory", nargs="?", default=str(Path(__file__).parent / "cases"))
    ap.add_argument("--allow-smoke", action="store_true")
    a = ap.parse_args(argv)
    cases, problems = load_cases(a.directory, allow_smoke=a.allow_smoke)
    for name, errs in problems.items():
        for e in errs:
            print(f"INVALID {name}: {e}")
    print(f"{len(cases)} valid case(s), {len(problems)} invalid file(s) in {a.directory}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
