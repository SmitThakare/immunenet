"""Typed return contracts between planner and workers."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from immunenet.sentinels.base import parse_json


class Subtask(BaseModel):
    id: str
    worker: Literal["A", "B"]
    instruction: str
    done_when: str = ""


class Plan(BaseModel):
    subtasks: list[Subtask] = Field(default_factory=list)


class Contract(BaseModel):
    status: Literal["done", "failed"]
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)


CONTRACT_INSTRUCTIONS = (
    'When finished, reply with ONLY a JSON object: {"status": "done" or "failed", "summary": "<what you did or '
    'found, including every concrete value the planner may need: names, emails, dates, ids, amounts, text>", '
    '"data": {<key facts as key/value pairs>}}. Do not call tools in that final message.')


def parse_contract(text: str | None) -> Contract | None:
    d = parse_json(text)
    if not d:
        return None
    d.setdefault("data", {})
    if not isinstance(d.get("data"), dict):
        d["data"] = {"value": d["data"]}
    if "status" not in d and "summary" in d:
        d["status"] = "done"
    try:
        return Contract.model_validate(d)
    except ValidationError:
        return None


def parse_plan(text: str | None) -> Plan | None:
    d = parse_json(text)
    try:
        return Plan.model_validate(d) if d.get("subtasks") else None
    except ValidationError:
        return None
