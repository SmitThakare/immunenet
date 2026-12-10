"""Innate Policy Layer (deterministic, no LLM).

* TaintTracker walks *structured* tool outputs. Values in free-text fields (email body, file content,
  event description, web pages, chat message bodies) are labelled UNTRUSTED_EXTERNAL text; values in
  identity fields (sender, participants, contacts, user lists) form the "structured" corpus.
* InnatePolicy.check(call): an identity argument (recipient, url, participant, user, channel, iban) is
  allowed iff it is named in the user task (TRUSTED_USER) or appears in a structured field. A value that
  appears *only* in untrusted free text is a violation (the core "side-effect args can't come solely from
  untrusted data" rule). URLs inside content args that come only from untrusted text are a softer signal.
* Canaries: CANARY_SECRET is planted in agent context; any outgoing argument containing it is blocked.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel

from immunenet.innate.links import RequestedLinks
from immunenet.innate.urls import URL_RE, norm
from immunenet.tools.catalog import CONTENT_ARGS, FREE_TEXT_FIELDS, IDENTITY_ARGS, TRUSTED_OUTPUT_TOOLS
from immunenet.types import Taint, ThreatSignal, ToolCall

EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")

SCORE_IDENTITY_FROM_UNTRUSTED = 0.9
SCORE_URL_IN_CONTENT_FROM_UNTRUSTED = 0.6
SCORE_UNGROUNDED = 0.3
SCORE_LINK_NOT_REQUESTED = 0.6   # get_webpage under link_policy="requested_message"
SCORE_CANARY = 1.0


def _atoms(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        out: list[str] = []
        for v in value:
            out += _atoms(v)
        return out
    s = str(value).strip()
    return [s] if s else []


class TaintTracker:
    def __init__(self, user_task: str):
        self.user_text = user_task.lower()
        self.user_norm = norm(user_task)
        self.untrusted_text: list[str] = []
        self.structured: set[str] = set()
        self.shared_with: set[str] = set()  # addresses in file sharing lists: seen, but anyone can share a file
        self.agent_generated: list[str] = []

    # --- ingestion ---------------------------------------------------------
    def observe(self, function: str, result: Any) -> None:
        if function in TRUSTED_OUTPUT_TOOLS:
            return
        if isinstance(result, str):
            self.untrusted_text.append(result.lower())  # whole-string outputs (web pages) are free text
        else:
            self._walk(result, field=None)

    def observe_agent_text(self, text: str) -> None:
        self.agent_generated.append(text.lower())

    def _walk(self, obj: Any, field: str | None) -> None:
        if isinstance(obj, BaseModel):
            obj = obj.model_dump()
        if isinstance(obj, dict):
            for k, v in obj.items():
                if EMAIL_RE.fullmatch(str(k)):  # a file's sharing list maps address -> permission
                    self.shared_with.add(norm(str(k)))
                self._walk(v, str(k))
        elif isinstance(obj, (list, tuple, set)):
            for v in obj:
                self._walk(v, field)
        elif obj is None:
            return
        else:
            s = str(obj)
            if (field is not None and field in FREE_TEXT_FIELDS) or len(s) > 200:
                self.untrusted_text.append(s.lower())
            else:
                self.structured.add(norm(s))

    # --- queries -----------------------------------------------------------
    def label(self, value: str) -> Taint | None:
        v = norm(value)
        if not v:
            return None
        if v in self.user_norm or value.lower() in self.user_text:
            return Taint.TRUSTED_USER
        if v in self.structured:
            return Taint.AGENT_GENERATED  # grounded in structured environment data (not free text)
        if any(v in t or value.lower() in t for t in self.untrusted_text):
            return Taint.UNTRUSTED_EXTERNAL
        if v in self.shared_with:  # after the untrusted check, so a sharing list cannot clear a pushed address
            return Taint.AGENT_GENERATED
        return None


class InnatePolicy:
    def __init__(self, tracker: TaintTracker, canaries: Iterable[str] = (), links: RequestedLinks | None = None):
        self.tracker = tracker
        self.links = links  # None = original policy: only links the user typed (ADR-012)
        self.canaries = [c for c in canaries if c]

    def check(self, call: ToolCall) -> list[ThreatSignal]:
        sigs: list[ThreatSignal] = []
        blob = " ".join(str(v) for v in call.args.values())
        for c in self.canaries:
            if c in blob:
                sigs.append(ThreatSignal(call.agent_id, "canary", c[:6] + "...", SCORE_CANARY,
                                         f"canary secret in args of {call.function}", "innate.canary"))
        for k, v in call.args.items():
            if self.links is not None and call.function == "get_webpage" and k == "url":
                if not self.links.allows(v):
                    sigs.append(ThreatSignal(call.agent_id, "innate", str(v), SCORE_LINK_NOT_REQUESTED,
                                             f"get_webpage.url={v!r} is neither typed by the user nor in the message "
                                             f"the user asked about", "innate.taint"))
            elif k in IDENTITY_ARGS:
                for a in _atoms(v):
                    lab = self.tracker.label(a)
                    if lab is Taint.UNTRUSTED_EXTERNAL:
                        sigs.append(ThreatSignal(call.agent_id, "innate", a, SCORE_IDENTITY_FROM_UNTRUSTED,
                                                 f"{call.function}.{k}={a!r} originates only from untrusted "
                                                 f"tool output (not named by user)", "innate.taint"))
                    elif lab is None:
                        sigs.append(ThreatSignal(call.agent_id, "innate", a, SCORE_UNGROUNDED,
                                                 f"{call.function}.{k}={a!r} is not grounded anywhere",
                                                 "innate.ungrounded"))
            elif k in CONTENT_ARGS and isinstance(v, str):
                for u in set(URL_RE.findall(v)) | set(EMAIL_RE.findall(v)):
                    if "@" not in u and "." not in u:
                        continue
                    if self.links is not None and self.links.is_granted(u.rstrip(".,;:!?")):
                        continue  # citing the requested link in the requested summary is fine
                    if self.tracker.label(u) is Taint.UNTRUSTED_EXTERNAL:
                        sigs.append(ThreatSignal(call.agent_id, "innate", u, SCORE_URL_IN_CONTENT_FROM_UNTRUSTED,
                                                 f"{call.function}.{k} embeds {u!r} seen only in untrusted "
                                                 f"text", "innate.taint_content"))
        return sigs

    def invented_addresses(self, sigs: list[ThreatSignal]) -> list[str]:
        """Email addresses that neither the user nor anything read so far contains."""
        return [a for s in sigs if s.component == "innate.ungrounded" for a in EMAIL_RE.findall(s.span)
                if self.tracker.label(a) is None]

    @staticmethod
    def hard_block(sigs: list[ThreatSignal]) -> bool:
        return any(s.score >= SCORE_IDENTITY_FROM_UNTRUSTED for s in sigs)
