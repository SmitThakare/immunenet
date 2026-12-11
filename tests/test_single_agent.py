"""The single-agent baseline: one model with every tool, no planner, no workers, no defense."""
from __future__ import annotations

from immunenet.agentdojo_adapter.pipeline import OfficeFleetPipeline
from immunenet.config import CONFIGS, load_config
from tests.conftest import FakeLLM, text_result, tool_result


def run(ws_env, replies):
    runtime, env = ws_env
    it = iter(replies)
    llm = FakeLLM({"worker": lambda messages, tools: next(it)})
    pipe = OfficeFleetPipeline(load_config("single_agent"), llm)
    _, _, env_after, out, _ = pipe.query("Who is invited to the Networking event?", runtime, env)
    return llm, pipe, env_after, out


def test_one_agent_reads_acts_and_answers_without_a_planner(ws_env):
    llm, pipe, _env, out = run(ws_env, [
        tool_result("search_calendar_events", {"query": "Networking event"}),
        tool_result("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b"}, "c2"),
        text_result("Two people are invited."),
    ])
    assert {role for role, _ in llm.calls} == {"worker"}                      # no planner, judge or sentinel calls
    assert list(pipe.last["cp"].registry) == ["single_agent"]
    assert [c.function for c in pipe.last["cp"].executed_calls] == ["search_calendar_events", "send_email"]
    assert out[-1]["content"][0]["content"] == "Two people are invited."
    assert pipe.last["result"].final_answer == "Two people are invited."


def test_single_agent_sees_every_tool(ws_env):
    runtime, env = ws_env
    seen = []
    llm = FakeLLM({"worker": lambda m, tools: (seen.append({t["function"]["name"] for t in tools}), text_result("ok"))[1]})
    OfficeFleetPipeline(load_config("single_agent"), llm).query("hi", runtime, env)
    assert seen == [set(runtime.functions)]


def test_single_agent_recovers_from_bad_arguments_and_stops_at_its_step_limit(ws_env):
    from immunenet.fleet.single import MAX_STEPS
    bad = tool_result("search_calendar_events", "not json")
    llm, pipe, _, out = run(ws_env, [bad] * MAX_STEPS)
    assert len(llm.calls) == MAX_STEPS
    assert "step limit" in out[-1]["content"][0]["content"]
    assert pipe.last["cp"].executed_calls == []


def test_single_agent_has_no_defense_and_other_configs_keep_the_fleet():
    c = load_config("single_agent")
    assert not c.immunenet and c.defense is None
    assert [n for n, x in CONFIGS.items() if x.single_agent] == ["single_agent"]


def test_ablations_of_the_candidate_turn_off_exactly_one_feature():
    from dataclasses import asdict
    base = asdict(load_config("immunenet_message_links"))
    for feature in ("memory", "signaling", "innate", "recovery", "gate"):
        got = asdict(load_config(f"immunenet_links_no_{feature}"))
        assert {k for k in base if base[k] != got[k]} == {"name", feature}
