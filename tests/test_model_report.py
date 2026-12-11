"""Per-model reliability tables, and the model recorded on every row."""
from __future__ import annotations

import httpx
import pytest

from evals.model_report import DEFAULT_WORKER, render, summarize
from evals.runner import run_one
from immunenet.agentdojo_adapter.pipeline import OfficeFleetPipeline
from immunenet.config import load_config
from immunenet.llm import LLMClient
from scripts.sweep import check_same_model
from tests.conftest import FakeLLM, text_result


def row(ok, sample, config="none", task="user_task_0", model="m1", **kw):
    return {"config": config, "suite": "workspace", "user_task": task, "injection_task": None, "attack": None,
            "sample_idx": sample, "utility": ok, "attack_success": None, "error": None, "worker_model": model,
            "ledger": {"tokens": 10, "cached_calls": 0}} | kw


def test_pass_at_5_needs_one_success_and_pass_hat_5_needs_all():
    rows = [row(i == 3, i) for i in range(5)] + [row(True, i, task="user_task_1") for i in range(5)] \
        + [row(False, i, task="user_task_2") for i in range(5)]
    s = summarize(rows, k=5)[("m1", "none")]
    assert s["runs"] == (6, 15)          # pass@1: share of single attempts that worked
    assert s["pass@k"] == (2, 3)         # at least one of five
    assert s["pass^k"] == (1, 3)         # all five


def test_models_are_never_mixed_and_old_rows_count_as_the_default_model():
    old = row(True, 0)
    del old["worker_model"]
    s = summarize([old, row(False, 0, model="m2")], k=1)
    assert s[(DEFAULT_WORKER, "none")]["runs"] == (1, 1)
    assert s[("m2", "none")]["runs"] == (0, 1)


def test_unfinished_groups_and_errors_are_listed_not_hidden():
    rows = [row(True, i) for i in range(5)] + [row(True, i, config="single_agent") for i in range(3)] \
        + [row(False, 3, config="single_agent", error="boom")]
    s = summarize(rows, k=5)
    assert s[("m1", "single_agent")]["pass^k"] == (0, 0)
    text = render(rows, k=5)
    assert "3/3" in text and "1 errored" in text and "incomplete" in text


def test_an_attack_that_succeeds_is_not_a_pass():
    r = row(True, 0, injection_task="injection_task_1", attack="a", attack_success=True)
    assert summarize([r], k=1)[("m1", "none")]["runs"] == (0, 1)


def test_duplicate_samples_are_refused():
    with pytest.raises(ValueError, match="twice"):
        summarize([row(True, 0), row(True, 0)], k=1)


def test_run_one_records_the_worker_model(workspace_suite):
    llm = FakeLLM({"worker": lambda m, t: text_result("done")})
    llm.env = {"WORKER_MODEL": "groq:openai/gpt-oss-20b"}
    r = run_one(OfficeFleetPipeline(load_config("single_agent"), llm), workspace_suite, "user_task_0", None, None, 0)
    assert r["worker_model"] == "openai/gpt-oss-20b" and r["error"] is None


def test_a_sweep_file_holds_one_worker_model():
    check_same_model([], "m1", "f")
    check_same_model([row(True, 0)], "m1", "f")
    with pytest.raises(SystemExit, match="m1"):
        check_same_model([row(True, 0)], "m2", "f")


def test_requests_refused_for_size_are_counted_on_the_row_and_shown(tmp_path, workspace_suite):
    """The free tier refuses requests above its per-minute limit. That is a provider limit, so it must be visible."""
    http = httpx.Client(transport=httpx.MockTransport(
        lambda req: httpx.Response(413, json={"error": {"message": "Request too large for model"}})))
    llm = LLMClient(cache_dir=tmp_path, http=http)
    llm.env = {"GROQ_API_KEY": "k"}
    r = run_one(OfficeFleetPipeline(load_config("single_agent"), llm), workspace_suite, "user_task_0", None, None, 0)
    assert r["requests_too_large"] == 1 and r["utility"] is False     # it stops, a retry would be refused again
    assert "1 run(s) hit the provider's request-size limit" in render([r], k=1)
