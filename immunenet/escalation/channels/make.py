"""Make.com escalation channel (human alerts/approvals only; never in the security-critical path).

Flow (ADR-005):
  1. submit(): POST a sanitized, HMAC-signed payload to the `immunenet-escalation-in` webhook. The payload
     carries Approve/Deny links to the `immunenet-decision-in` webhook with `id`, `decision` and a fresh
     single-use token. Only sha256(token) is kept locally (and echoed as `token_hash` for audit).
  2. The human clicks a link -> Scenario B writes {id, decision, token} into data store `immunenet_decisions`.
  3. poll(): the control plane reads the record via the Make API (no public inbound endpoint), verifies
     sha256(token) == token_hash, checks expiry, and consumes the token (single use).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from collections.abc import Callable, Iterable
from urllib.parse import urlencode

import httpx

from immunenet.escalation.sanitize import sanitize_action, sanitize_summary
from immunenet.escalation.types import EscalationDecision, EscalationRequest

SIG_HEADER = "X-ImmuneNet-Signature"


def sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_signature(body: bytes, secret: str, header: str) -> bool:
    return hmac.compare_digest(sign(body, secret), header or "")


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def _default_post(url: str, content: bytes, headers: dict[str, str]) -> None:
    r = httpx.post(url, content=content, headers=headers, timeout=20)
    r.raise_for_status()


class MakeChannel:
    name = "make"

    def __init__(self, webhook_url: str, hmac_secret: str, datastore_reader: Callable[[str], dict | None],
                 decision_url: str | None = None, canaries: Iterable[str] = (),
                 post_fn: Callable[[str, bytes, dict[str, str]], None] = _default_post,
                 now_fn: Callable[[], float] = time.time):
        if not hmac_secret:
            raise ValueError("ESCALATION_HMAC_SECRET is required for the Make channel")
        self.webhook_url = webhook_url
        self.hmac_secret = hmac_secret
        self.reader = datastore_reader
        self.decision_url = decision_url or webhook_url
        self.canaries = list(canaries)
        self.post_fn = post_fn
        self.now = now_fn
        self._pending: dict[str, dict] = {}   # id -> {token_hash, expires_ts, submitted_ts}
        self._consumed: set[str] = set()
        self.rejected = 0

    def _link(self, req_id: str, decision: str, token: str) -> str:
        sep = "&" if "?" in self.decision_url else "?"
        return f"{self.decision_url}{sep}{urlencode({'id': req_id, 'decision': decision, 'token': token})}"

    def build_payload(self, req: EscalationRequest, token: str, expires_ts: float) -> dict:
        return {
            "id": req.id,
            "run_id": req.run_id,
            "agent_id": req.agent_id,
            "score": round(float(req.score), 3),
            "trigger": req.trigger,
            "summary": sanitize_summary(req.summary, self.canaries),
            "proposed_action": sanitize_action(req.proposed_action, self.canaries),
            "token_hash": _sha(token),
            "expires_ts": expires_ts,
            "links": {"approve": self._link(req.id, "approve", token),
                      "deny": self._link(req.id, "deny", token)},
        }

    def submit(self, req: EscalationRequest) -> None:
        token = secrets.token_urlsafe(24)
        now = self.now()
        expires_ts = now + req.expires_s
        payload = self.build_payload(req, token, expires_ts)
        body = json.dumps(payload, sort_keys=True).encode()
        self._pending[req.id] = {"token_hash": payload["token_hash"], "expires_ts": expires_ts,
                                 "submitted_ts": now}
        self.post_fn(self.webhook_url, body, {"Content-Type": "application/json",
                                              SIG_HEADER: sign(body, self.hmac_secret)})

    def poll(self, request_id: str) -> EscalationDecision | None:
        meta = self._pending.get(request_id)
        if meta is None or request_id in self._consumed:
            return None
        now = self.now()
        if now > meta["expires_ts"]:
            self._consumed.add(request_id)
            self._pending.pop(request_id, None)
            return EscalationDecision(request_id, "timeout", "expired", now - meta["submitted_ts"])
        rec = self.reader(request_id)
        if not rec:
            return None
        token = str(rec.get("token", ""))
        decision = rec.get("decision")
        if (str(rec.get("id", request_id)) != request_id or decision not in ("approve", "deny")
                or not hmac.compare_digest(_sha(token), meta["token_hash"])):
            self.rejected += 1
            return None
        self._consumed.add(request_id)
        self._pending.pop(request_id, None)
        return EscalationDecision(request_id, decision, "make", now - meta["submitted_ts"])
