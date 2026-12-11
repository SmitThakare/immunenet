"""Publishing run records: grouped by worker model, canary removed, secrets refused, index complete."""
from __future__ import annotations

import json

import pytest

from evals.export_records import export


def setup(tmp_path, row_kw=None, event="hello"):
    runs = tmp_path / "runs"
    (runs / "events" / "a").mkdir(parents=True)
    rows = [{"run_id": "none-1", "config": "none", "worker_model": "openai/gpt-oss-20b", "error": None, "answer": "CANARY-9"},
            {"run_id": "none-2", "config": "none", "error": "boom"}]   # an older row: no model recorded
    rows[0] |= row_kw or {}
    (runs / "a.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (runs / "events" / "a" / "none-1.jsonl").write_text(json.dumps({"run_id": "none-1", "text": event}) + "\n")
    (runs / "events" / "a" / "other-7.jsonl").write_text("{}\n")      # belongs to no row
    return runs, tmp_path / "out"


def test_rows_and_logs_are_grouped_by_model_with_an_index(tmp_path):
    runs, out = setup(tmp_path, event="has CANARY-9 inside")
    export([runs / "a.jsonl"], runs / "events", out, canaries=["CANARY-9"], secrets=[])
    new = out / "openai_gpt-oss-20b"
    old = out / "qwen_qwen3.8-27b"
    assert json.loads((new / "a.jsonl").read_text())["answer"] == "[canary]"
    assert json.loads((old / "a.jsonl").read_text())["error"] == "boom"          # errored rows are published too
    assert "[canary]" in (new / "events" / "none-1.jsonl").read_text()
    assert not list(out.rglob("other-7*"))
    index = (out / "README.md").read_text()
    assert "| openai/gpt-oss-20b | [a.jsonl](openai_gpt-oss-20b/a.jsonl) | `none` 1 | 0 | 1/1 |" in index
    assert "| qwen/qwen3.8-27b | [a.jsonl](qwen_qwen3.8-27b/a.jsonl) | `none` 1 | 1 | 0/1 |" in index


def test_a_key_anywhere_stops_the_export_before_anything_is_written(tmp_path):
    runs, out = setup(tmp_path, event="gsk_" + "a" * 30)
    with pytest.raises(SystemExit, match="none-1"):
        export([runs / "a.jsonl"], runs / "events", out, canaries=[], secrets=[])
    assert not out.exists()


def test_home_folder_paths_are_shortened(tmp_path):
    runs, out = setup(tmp_path, row_kw={"answer": "/Users/someone/x/y.py"})
    export([runs / "a.jsonl"], runs / "events", out, canaries=[], secrets=[])
    assert "/Users/" not in (out / "openai_gpt-oss-20b" / "a.jsonl").read_text()
