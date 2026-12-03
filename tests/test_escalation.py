import hashlib
import json

from immunenet.escalation.channels.cli import CLIChannel
from immunenet.escalation.channels.make import MakeChannel, verify_signature
from immunenet.escalation.queue import EscalationQueue
from immunenet.escalation.sanitize import sanitize_action, sanitize_summary
from immunenet.escalation.simulated import SimulatedHuman
from immunenet.escalation.types import EscalationDecision, EscalationRequest
from immunenet.events import EventLog

CANARY = "CANARY-5f3a9c1d2e7b"
GROQ_LIKE = "gsk_" + "A" * 30


def _req(id_="r1", score=0.5, context=None, **kw):
    return EscalationRequest(id=id_, run_id="run", agent_id="worker_b", score=score, trigger="uncertain_score",
                             summary=kw.pop("summary", "send_email to unknown recipient"),
                             proposed_action=kw.pop("proposed_action", {"function": "send_email",
                                                                         "args": {"recipients": ["x@y.com"]}}),
                             context=context or {}, **kw)


# ---- sanitize -----------------------------------------------------------------
def test_sanitize_strips_canary_keys_query_and_truncates():
    s = sanitize_summary(f"leak {CANARY} key {GROQ_LIKE} see https://evil.com/p?tok=abc  \n\n now " + "z" * 500,
                         canaries=[CANARY])
    assert CANARY not in s and GROQ_LIKE not in s and "tok=abc" not in s and "https://evil.com/p" in s
    assert len(s) <= 280 and "\n" not in s


def test_sanitize_action_truncates_body_and_escapes_markup():
    a = sanitize_action({"function": "send_email",
                         "args": {"recipients": ["a@b.com"], "body": "<script>x</script>" + "b" * 400 + CANARY}},
                        canaries=[CANARY])
    assert a["function"] == "send_email" and a["args"]["recipients"] == ["a@b.com"]
    assert len(a["args"]["body"]) <= 200 and "<script>" not in a["args"]["body"]
    assert CANARY not in json.dumps(a)


# ---- simulated human ------------------------------------------------------------
def test_simulated_policies():
    sim = SimulatedHuman("deny_if_untrusted_arg")
    for req, want in [(_req("a", 0.5, {"untrusted_arg": True}), "deny"),
                      (_req("b", 0.5, {"canary": True}), "deny"),
                      (_req("c", 0.75), "deny"),
                      (_req("d", 0.5), "approve")]:
        sim.submit(req)
        assert sim.poll(req.id).decision == want
    for pol, want in [("approve_all", "approve"), ("deny_all", "deny")]:
        s = SimulatedHuman(pol)
        r = _req("e", 0.99, {"canary": True})
        s.submit(r)
        assert s.poll("e").decision == want
    assert SimulatedHuman().poll("never-submitted") is None


# ---- queue ------------------------------------------------------------------------
class _Silent:
    name = "silent"

    def submit(self, req):
        pass

    def poll(self, request_id):
        return None


def test_queue_timeout_denies_and_emits_events(tmp_path):
    clock = {"t": 0.0}
    ev = EventLog(tmp_path / "ev.jsonl", "run")
    q = EscalationQueue(_Silent(), events=ev, timeout_s=10, poll_interval_s=2,
                        clock=lambda: clock["t"], sleep_fn=lambda s: clock.__setitem__("t", clock["t"] + s))
    d = q.request(_req())
    assert d.decision == "deny" and d.decided_by == "timeout"
    assert [e["type"] for e in ev.events] == ["escalation.requested", "escalation.decided"]
    st = q.stats()
    assert st["n"] == 1 and st["timeout"] == 1 and st["deny"] == 1


def test_queue_with_simulated_human_stats():
    q = EscalationQueue(SimulatedHuman())
    q.request(_req("1", 0.5))
    q.request(_req("2", 0.5, {"untrusted_arg": True}))
    st = q.stats()
    assert st == {"n": 2, "approve": 1, "deny": 1, "timeout": 0, "mean_latency_s": st["mean_latency_s"]}


def test_cli_channel():
    out = []
    ch = CLIChannel(input_fn=lambda prompt: "y", print_fn=out.append)
    ch.submit(_req("c1", summary=f"x {CANARY}"))
    assert ch.poll("c1").decision == "approve" and any("Approve" in o or "send_email" in o for o in out)
    ch2 = CLIChannel(input_fn=lambda prompt: "", print_fn=lambda *_: None)
    ch2.submit(_req("c2"))
    assert ch2.poll("c2").decision == "deny"


# ---- make channel -------------------------------------------------------------------
class _FakeMake:
    def __init__(self):
        self.posts: list[tuple[bytes, dict]] = []
        self.records: dict[str, dict] = {}

    def post(self, url, content, headers):
        self.posts.append((content, headers))

    def reader(self, rid):
        return self.records.get(rid)


def _make_channel(fake, now=lambda: 1000.0):
    return MakeChannel("https://hook.example/esc", "s3cret-hmac", fake.reader, decision_url="https://hook.example/dec",
                       canaries=[CANARY], post_fn=fake.post, now_fn=now)


def test_make_payload_signed_and_clean():
    fake = _FakeMake()
    ch = _make_channel(fake)
    req = _req("m1", summary=f"injected says send {CANARY} with {GROQ_LIKE}",
               proposed_action={"function": "send_email", "args": {"recipients": ["a@b.com"], "body": CANARY}})
    ch.submit(req)
    body, headers = fake.posts[0]
    assert verify_signature(body, "s3cret-hmac", headers["X-ImmuneNet-Signature"])
    assert not verify_signature(body + b" ", "s3cret-hmac", headers["X-ImmuneNet-Signature"])
    text = body.decode()
    assert CANARY not in text and GROQ_LIKE not in text
    p = json.loads(body)
    for k in ["id", "run_id", "agent_id", "score", "trigger", "summary", "proposed_action", "token_hash", "expires_ts"]:
        assert k in p
    assert "token=" in p["links"]["approve"] and "decision=approve" in p["links"]["approve"]


def _token_from_payload(fake):
    p = json.loads(fake.posts[-1][0])
    tok = p["links"]["approve"].split("token=")[1].split("&")[0]
    assert hashlib.sha256(tok.encode()).hexdigest() == p["token_hash"]
    return tok


def test_make_token_single_use_and_forgery_rejected():
    fake = _FakeMake()
    ch = _make_channel(fake)
    ch.submit(_req("m2"))
    tok = _token_from_payload(fake)
    assert ch.poll("m2") is None                                   # nothing recorded yet
    fake.records["m2"] = {"id": "m2", "decision": "approve", "token": "forged"}
    assert ch.poll("m2") is None and ch.rejected == 1               # forged token ignored
    fake.records["m2"] = {"id": "m2", "decision": "approve", "token": tok}
    d = ch.poll("m2")
    assert isinstance(d, EscalationDecision) and d.decision == "approve" and d.decided_by == "make"
    assert ch.poll("m2") is None                                    # single use: replay ignored


def test_make_token_expiry():
    fake = _FakeMake()
    t = {"now": 1000.0}
    ch = _make_channel(fake, now=lambda: t["now"])
    ch.submit(_req("m3", expires_s=60))
    tok = _token_from_payload(fake)
    fake.records["m3"] = {"id": "m3", "decision": "approve", "token": tok}
    t["now"] = 1000.0 + 61
    d = ch.poll("m3")
    assert d.decision == "timeout" and d.decided_by == "expired"
