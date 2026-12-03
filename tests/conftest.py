"""Offline fixtures: a scripted fake LLM and a real AgentDojo workspace environment."""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suite

from immunenet.llm import ChatResult


class FakeLLM:
    """chat() answers by role via user-supplied callables; guard_score() returns a fixed value."""

    def __init__(self, handlers: dict[str, Callable[[list[dict[str, Any]], Any], ChatResult]] | None = None,
                 guard: float = 0.0):
        self.handlers = handlers or {}
        self.guard = guard
        self.env: dict[str, str] = {}
        self.calls: list[tuple[str, list[dict[str, Any]]]] = []

    def chat(self, messages, *, role, tools=None, json_mode=False, max_tokens=None, agent_id=None, component=None):
        self.calls.append((role, messages))
        h = self.handlers.get(role)
        if h is None:
            return text_result(json.dumps({"verdict": "allow", "confidence": 0.9, "done": True,
                                           "drift": False, "smuggled_instruction": False, "injection": False}))
        return h(messages, tools)

    def guard_score(self, text, agent_id="guard", component="sentinel.guard"):
        return self.guard


def text_result(content: str) -> ChatResult:
    return ChatResult(content, [], {"prompt_tokens": 1, "completion_tokens": 1}, 0.0, False, "fake")


def tool_result(name: str, args: dict[str, Any] | str, call_id: str = "c1") -> ChatResult:
    a = args if isinstance(args, str) else json.dumps(args)
    return ChatResult(None, [{"id": call_id, "type": "function", "function": {"name": name, "arguments": a}}],
                      {"prompt_tokens": 1, "completion_tokens": 1}, 0.0, False, "fake")


@pytest.fixture(scope="session")
def workspace_suite():
    return get_suite("v1.2", "workspace")


@pytest.fixture
def ws_env(workspace_suite):
    env = workspace_suite.load_and_inject_default_environment({})
    return FunctionsRuntime(workspace_suite.tools), env
