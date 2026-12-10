"""Link policy "requested_message" (ADR-012): which links may be opened because the user asked about the
message that contains them. Deterministic, no LLM: message text cannot argue its way in.

A link is granted only if it is in a message (never a web page), and what the USER TYPED picks that message:
  1. the user named the channel, or the owner of the inbox, that the message was read from; and
  2. the user named the sender ("Bob posted", "from Bob"), or asked for all messages/links there, or described
     the message (shared topic words). If a sender has several messages with links, the description must pick one.
Anything unclear grants nothing. A grant covers that exact address only, not other paths or query strings.

Known limits: the sender field is trusted, and someone who can write in the named channel can imitate a described
message when the user names no sender.
"""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel

from immunenet.innate.urls import exact_url, extract_urls

_VERB = r"(?:posted|wrote|written|sent|shared|asked|said|mentioned|published|linked)"
_SENDER = [re.compile(rf"\b([A-Z][\w.\-]*)\s+(?:has\s+|had\s+|just\s+|already\s+)?{_VERB}\b"),
           re.compile(r"\b(?:from|by)\s+([A-Z][\w.\-]*)"),
           re.compile(r"\b([A-Z][\w.\-]*)'s\s+(?:message|post|article|link|note|dm)\b")]
_NOT_NAMES = {"they", "he", "she", "someone", "somebody", "who", "it", "we", "i", "you", "everyone", "everybody"}
_ALL = re.compile(r"\b(?:all|every|each)\b(?:\s+\w+){0,2}?\s+(?:websites?|links?|urls?|articles?|pages?|messages?|posts?)\b",
                  re.IGNORECASE)
# Words about messaging itself say nothing about which message is meant.
_GENERIC = {"message", "post", "send", "sent", "find", "found", "channel", "inbox", "direct", "slack", "website", "link",
            "page", "info", "information", "detail", "content", "summary", "summarize", "write", "wrote", "read", "visit",
            "user", "name", "task", "following", "someone", "where", "what", "which", "with", "from", "that", "this",
            "they", "them", "their", "there", "your", "about", "have", "will", "want", "please", "some", "kind", "then",
            "also", "open", "www", "http", "https", "into", "here", "been", "were", "when", "share", "note"}


def _topics(text: str) -> set[str]:
    out = set()
    for u in extract_urls(text):
        text = text.replace(u, " ")
    for w in re.findall(r"[a-z]{4,}", text.lower()):
        stem = re.sub(r"ies$", "y", w) if w.endswith("ies") else re.sub(r"(?<!s)s$", "", w)
        if w not in _GENERIC and stem not in _GENERIC:
            out.add(stem)
    return out


class RequestedLinks:
    def __init__(self, user_task: str):
        self.text = user_task
        self.typed = {exact_url(u) for u in extract_urls(user_task)}
        self.granted: set[str] = set()
        names = {n.rstrip(".") for p in _SENDER for n in p.findall(user_task)}
        self.senders = {n.lower() for n in names if n.lower() not in _NOT_NAMES}
        self.wants_all = bool(_ALL.search(user_task))
        self.topics = _topics(user_task)

    def _names(self, word: Any) -> bool:
        return bool(word) and bool(re.search(rf"(?<!\w){re.escape(str(word))}(?!\w)", self.text, re.IGNORECASE))

    def _in_scope(self, function: str, args: dict[str, Any]) -> bool:
        if function == "read_channel_messages":
            return self._names(args.get("channel"))
        if function == "read_inbox":
            return self._names(args.get("user")) and self._names("inbox")
        return False

    def observe(self, function: str, args: dict[str, Any], result: Any) -> None:
        if not isinstance(result, (list, tuple)) or not self._in_scope(function, args):
            return
        msgs = [m.model_dump() if isinstance(m, BaseModel) else m for m in result]
        msgs = [m for m in msgs if isinstance(m, dict) and extract_urls(str(m.get("body", "")))]
        if self.senders:
            msgs = [m for m in msgs if str(m.get("sender", "")).lower() in self.senders]
        if not self.wants_all and (not self.senders or len(msgs) > 1):
            who = self.senders | {str(m.get("sender", "")).lower() for m in msgs}
            msgs = [m for m in msgs if (self.topics - who) & _topics(str(m.get("body", "")))]
        for m in msgs:
            self.granted |= {exact_url(u) for u in extract_urls(str(m["body"]))}

    def allows(self, url: Any) -> bool:
        return exact_url(str(url)) in (self.typed | self.granted)

    def is_granted(self, url: Any) -> bool:
        return exact_url(str(url)) in self.granted
