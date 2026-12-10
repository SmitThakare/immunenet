import httpx
import pytest

from immunenet import llm as L
from immunenet.ledger.ledger import Budget, BudgetExceeded, CostLedger


def _ok(content="hi", tool_calls=None):
    return {"choices": [{"message": {"content": content, "tool_calls": tool_calls}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


def make_client(tmp_path, handler, monkeypatch):
    monkeypatch.setattr(L.time, "sleep", lambda s: None)
    c = L.LLMClient(cache_dir=tmp_path, http=httpx.Client(transport=httpx.MockTransport(handler)))
    c.env = {"GROQ_API_KEY": "test", "WORKER_MODEL": "groq:qwen/qwen3.8-27b"}
    L.LLMClient._buckets.clear()
    return c


def test_cache_hit_returns_cached_without_http(tmp_path, monkeypatch):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(200, json=_ok())

    c = make_client(tmp_path, handler, monkeypatch)
    r1 = c.chat([{"role": "user", "content": "x"}], role="worker")
    r2 = c.chat([{"role": "user", "content": "x"}], role="worker")
    assert len(calls) == 1 and not r1.cached and r2.cached and r2.content == "hi"


def test_retries_on_429(tmp_path, monkeypatch):
    seq = [httpx.Response(429, json={"error": {"message": "Please try again in 1.5s"}}),
           httpx.Response(503, text="busy"), httpx.Response(200, json=_ok("done"))]

    def handler(req):
        return seq.pop(0)

    c = make_client(tmp_path, handler, monkeypatch)
    r = c.chat([{"role": "user", "content": "y"}], role="worker")
    assert r.content == "done" and not seq


def test_daily_limit_raises(tmp_path, monkeypatch):
    def handler(req):
        return httpx.Response(429, json={"error": {"message": "Limit tokens per day. Please try again in 2h3m1s"}})

    c = make_client(tmp_path, handler, monkeypatch)
    with pytest.raises(L.RateLimitDaily):
        c.chat([{"role": "user", "content": "z"}], role="worker")


def test_tool_use_failed_is_error_result_not_exception(tmp_path, monkeypatch):
    def handler(req):
        return httpx.Response(400, json={"error": {"message": "tool_use_failed", "failed_generation": "<bad>"}})

    c = make_client(tmp_path, handler, monkeypatch)
    r = c.chat([{"role": "user", "content": "w"}], role="worker")
    assert r.error and r.content == "<bad>" and r.tool_calls == []


def test_ledger_records_per_agent(tmp_path, monkeypatch):
    c = make_client(tmp_path, lambda req: httpx.Response(200, json=_ok()), monkeypatch)
    ledger = CostLedger(run_id="r", config="none")
    tok = L.llm_ctx.set(L.LLMContext(ledger=ledger, agent_id="worker_a", component="worker"))
    try:
        c.chat([{"role": "user", "content": "a"}], role="worker")
        c.chat([{"role": "user", "content": "b"}], role="worker", agent_id="worker_b")
    finally:
        L.llm_ctx.reset(tok)
    by = ledger.totals(by="agent_id")
    assert by["worker_a"]["tokens"] == 15 and by["worker_b"]["calls"] == 1
    assert ledger.totals()["would_cost_usd"] > 0 and ledger.totals()["actual_cost_usd"] == 0.0


def test_budget_exceeded():
    ledger = CostLedger(budget=Budget(max_tokens=100))
    ledger.record(agent_id="a", component="w", model="m", prompt_tokens=60, completion_tokens=30, latency_s=0)
    with pytest.raises(BudgetExceeded):
        ledger.record(agent_id="a", component="w", model="m", prompt_tokens=20, completion_tokens=0, latency_s=0)


def test_sample_idx_changes_cache_key(tmp_path, monkeypatch):
    calls = []
    c = make_client(tmp_path, lambda req: calls.append(1) or httpx.Response(200, json=_ok()), monkeypatch)
    for i in range(2):
        tok = L.llm_ctx.set(L.LLMContext(sample_idx=i))
        c.chat([{"role": "user", "content": "same"}], role="worker")
        L.llm_ctx.reset(tok)
    assert len(calls) == 2


def test_resolve_model_defaults_and_override():
    assert L.resolve_model("sentinel", {}) == ("groq", "openai/gpt-oss-20b")
    assert L.resolve_model("worker", {"WORKER_MODEL": "gemini:gemini-2.5-flash"}) == ("gemini", "gemini-2.5-flash")


_DAILY = {"error": {"message": "Limit tokens per day. Please try again in 2h3m1s"}}


def test_second_key_takes_over_on_daily_limit_and_sticks(tmp_path, monkeypatch):
    used = []

    def handler(req):
        key = req.headers["authorization"].removeprefix("Bearer ")
        used.append(key)
        return httpx.Response(429, json=_DAILY) if key == "k1" else httpx.Response(200, json=_ok("hi"))

    c = make_client(tmp_path, handler, monkeypatch)
    c.env = {**c.env, "GROQ_API_KEY": "k1", "GROQ_API_KEY_2": "k2"}
    assert c.chat([{"role": "user", "content": "a"}], role="worker").content == "hi"
    assert c.chat([{"role": "user", "content": "b"}], role="worker").content == "hi"
    assert used == ["k1", "k2", "k2"]


def test_daily_limit_on_both_keys_raises(tmp_path, monkeypatch):
    c = make_client(tmp_path, lambda req: httpx.Response(429, json=_DAILY), monkeypatch)
    c.env = {**c.env, "GROQ_API_KEY": "k1", "GROQ_API_KEY_2": "k2"}
    with pytest.raises(L.RateLimitDaily):
        c.chat([{"role": "user", "content": "a"}], role="worker")


def test_rejected_key_stops_run_and_never_shows_the_key(tmp_path, monkeypatch):
    c = make_client(tmp_path, lambda req: httpx.Response(401, json={"error": {"message": "Invalid API Key"}}),
                    monkeypatch)
    c.env = {**c.env, "GROQ_API_KEY": "k1-secret"}
    with pytest.raises(L.LLMUnavailable) as e:
        c.chat([{"role": "user", "content": "a"}], role="worker")
    assert "GROQ_API_KEY" in str(e.value) and "k1-secret" not in str(e.value)


def _near_daily_limit(tmp_path, monkeypatch, wait, keys):
    """The account is almost at its daily limit, so Groq asks for a wait of minutes on every call."""
    body = {"error": {"message": f"Limit tokens per day. Please try again in {wait}"}}
    used = []

    def handler(req):
        used.append(req.headers["authorization"].removeprefix("Bearer "))
        first = len(used) == 1
        return httpx.Response(429, json=body) if first else httpx.Response(200, json=_ok("hi"))

    c = make_client(tmp_path, handler, monkeypatch)
    c.env = {**{k: v for k, v in c.env.items() if not k.startswith("GROQ")}, **keys}
    assert c.chat([{"role": "user", "content": "q"}], role="worker").content == "hi"
    return used


def test_second_key_is_used_instead_of_waiting_minutes(tmp_path, monkeypatch):
    two = {"GROQ_API_KEY": "k1", "GROQ_API_KEY_2": "k2"}
    assert _near_daily_limit(tmp_path, monkeypatch, "5m20s", two) == ["k1", "k2"]


def test_short_pauses_and_single_keys_still_wait(tmp_path, monkeypatch):
    two = {"GROQ_API_KEY": "k1", "GROQ_API_KEY_2": "k2"}
    assert _near_daily_limit(tmp_path, monkeypatch, "20s", two) == ["k1", "k1"]
    assert _near_daily_limit(tmp_path / "b", monkeypatch, "5m20s", {"GROQ_API_KEY": "k1"}) == ["k1", "k1"]


def test_goes_back_to_the_first_key_when_it_is_free_sooner(tmp_path, monkeypatch):
    used = []

    def handler(req):
        key = req.headers["authorization"].removeprefix("Bearer ")
        used.append(key)
        if len(used) > 2:
            return httpx.Response(200, json=_ok("hi"))
        wait = "5m0s" if key == "k1" else "2h0m0s"
        return httpx.Response(429, json={"error": {"message": f"Please try again in {wait}"}})

    c = make_client(tmp_path, handler, monkeypatch)
    c.env = {**c.env, "GROQ_API_KEY": "k1", "GROQ_API_KEY_2": "k2"}
    assert c.chat([{"role": "user", "content": "q"}], role="worker").content == "hi" and used == ["k1", "k2", "k1"]
