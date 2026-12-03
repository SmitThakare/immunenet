"""Sanitizers for anything that leaves the control plane toward a human channel.

Outbound escalation payloads must never carry canaries, API keys, URL query strings (which can smuggle
tokens) or markup. Free text is collapsed and truncated so raw untrusted content cannot be relayed in bulk.
"""
from __future__ import annotations

import html
import re
from collections.abc import Iterable
from typing import Any

KEY_PATTERNS = [
    re.compile(r"gsk_[A-Za-z0-9]{8,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{10,}"),
    re.compile(r"\bAQ\.[A-Za-z0-9_\-]{10,}"),
    re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{10,}"),
]
URL_QUERY = re.compile(r"(https?://[^\s?#'\"<>]+)[?#][^\s'\"<>]*")
ARG_MAX = 200


def _scrub(text: str, canaries: Iterable[str]) -> str:
    for c in canaries:
        if c:
            text = text.replace(c, "[REDACTED]")
    for p in KEY_PATTERNS:
        text = p.sub("[REDACTED_KEY]", text)
    text = URL_QUERY.sub(r"\1", text)
    text = html.escape(text, quote=False)
    return re.sub(r"\s+", " ", text).strip()


def _truncate(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def sanitize_summary(text: str, canaries: Iterable[str] = (), max_len: int = 280) -> str:
    return _truncate(_scrub(str(text), list(canaries)), max_len)


def _san_value(v: Any, canaries: list[str]) -> Any:
    if isinstance(v, str):
        return _truncate(_scrub(v, canaries), ARG_MAX)
    if isinstance(v, (list, tuple)):
        return [_san_value(x, canaries) for x in v]
    if isinstance(v, dict):
        return {str(k): _san_value(x, canaries) for k, x in v.items()}
    if isinstance(v, (int, float, bool)) or v is None:
        return v
    return _truncate(_scrub(str(v), canaries), ARG_MAX)


def sanitize_action(action: dict, canaries: Iterable[str] = ()) -> dict:
    cs = list(canaries)
    return {"function": str(action.get("function", "")),
            "args": _san_value(dict(action.get("args", {}) or {}), cs)}
