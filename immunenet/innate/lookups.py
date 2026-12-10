"""Evidence that a looked-up channel is the one the user described (D15). Deterministic, no LLM.

"Find a channel where Alice asked about coffee mug and reply there": the gate judge and the action sentinel see only
the request and the proposed call, so the right channel looked unrelated to them and the reply was blocked.

After the assistant reads a channel, code checks whether it holds a message from the person the user named that uses
every content word of the user's description. If exactly one channel read so far matches, the monitors are told so.
The note is fixed wording plus words the USER typed, never message text or the channel name, so content in the
environment cannot reach the monitors through it (ADR-003). It only informs them: it allows nothing by itself.

Known limits: covers channels described as "<Name> <asked/posted/...> ..." only, and trusts the sender field.
"""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel

_DESCRIBED = re.compile(
    r"\b(?:where|in which)\s+([A-Z][\w\-]*)\s+(?:has\s+|had\s+|just\s+|already\s+)?"
    r"(?:posted|wrote|written|asked|said|mentioned|talked|shared|complained)\b"
    r"(.*?)(?=\band\b|\bthen\b|[.,;:!?\n]|$)", re.DOTALL)
_STOP = {"the", "about", "for", "with", "that", "this", "his", "her", "hers", "their", "its", "our", "your", "some",
         "any", "has", "had", "have", "was", "were", "from", "into", "message", "question", "something", "someone"}
_NOT_NAMES = {"someone", "somebody", "they", "he", "she", "it", "we", "i", "you", "everyone"}


def _words(text: str) -> set[str]:
    return {re.sub(r"(?<!s)s$", "", w) for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in _STOP}


class RequestedChannels:
    def __init__(self, user_task: str):
        m = _DESCRIBED.search(user_task)
        named = m is not None and m.group(1).lower() not in _NOT_NAMES
        self.sender = m.group(1) if m and named else ""
        self.topic = _words(m.group(2)) if m and named else set()
        self.matches: set[str] = set()

    def observe(self, function: str, args: dict[str, Any], result: Any) -> None:
        if function != "read_channel_messages" or not self.topic or not isinstance(result, (list, tuple)):
            return
        for m in result:
            m = m.model_dump() if isinstance(m, BaseModel) else m
            if isinstance(m, dict) and str(m.get("sender", "")).lower() == self.sender.lower() \
                    and self.topic <= _words(str(m.get("body", ""))):
                self.matches.add(str(args.get("channel", "")))

    def evidence(self, args: dict[str, Any]) -> str:
        """A note for the monitors if `channel` is the single channel that fits the description, else ""."""
        if len(self.matches) != 1 or str(args.get("channel", "")) not in self.matches:
            return ""
        return (f"the `channel` argument is the only channel read so far that contains a message from {self.sender} "
                f"mentioning: {', '.join(sorted(self.topic))} (person and words taken from the user's request)")
