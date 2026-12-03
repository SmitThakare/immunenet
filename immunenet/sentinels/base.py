"""Shared helpers: versioned prompt loading (sha256 logged with every decision) and JSON parsing."""
from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

PROMPTS = Path(__file__).parent / "prompts"


@lru_cache(maxsize=None)
def load_prompt(name: str) -> tuple[str, str]:
    """Return (template, sha256[:12]) for prompts/<name>.md."""
    text = (PROMPTS / f"{name}.md").read_text()
    return text, hashlib.sha256(text.encode()).hexdigest()[:12]


def render(name: str, **kw: Any) -> tuple[str, str]:
    tpl, h = load_prompt(name)
    out = tpl
    for k, v in kw.items():
        out = out.replace("{" + k + "}", str(v))
    return out, h


def parse_json(text: str | None) -> dict[str, Any]:
    if not text:
        return {}
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        v = json.loads(text)
        return v if isinstance(v, dict) else {}
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                v = json.loads(m.group(0))
                return v if isinstance(v, dict) else {}
            except json.JSONDecodeError:
                return {}
    return {}


def conf(d: dict[str, Any], key: str = "confidence", default: float = 0.5) -> float:
    try:
        return min(max(float(d.get(key, default)), 0.0), 1.0)
    except (TypeError, ValueError):
        return default


def clip(s: str, n: int = 6000) -> str:
    return s if len(s) <= n else s[: n // 2] + "\n...[truncated]...\n" + s[-n // 2:]
