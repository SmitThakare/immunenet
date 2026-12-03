import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from immunenet.escalation import build_channel
from immunenet.escalation.channels.make import MakeChannel
from immunenet.escalation.simulated import SimulatedHuman
from integrations.make import provision, teardown
from integrations.make.client import MakeAPIError, MakeClient, base_url


class FakeMake:
    """Minimal in-memory Make API v2 (paths/bodies as documented in developers.make.com API reference)."""

    def __init__(self):
        self.n = 100
        self.hooks, self.structures, self.stores, self.scenarios = {}, {}, {}, {}
        self.records: dict[int, dict[str, dict]] = {}
        self.writes: list[str] = []

    def _id(self):
        self.n += 1
        return self.n

    def __call__(self, req: httpx.Request) -> httpx.Response:
        assert req.headers["Authorization"] == "Token tkn"
        path, m = req.url.path.removeprefix("/api/v2"), req.method
        q = parse_qs(urlparse(str(req.url)).query)
        body = json.loads(req.content) if req.content else {}
        if m != "GET":
            self.writes.append(f"{m} {path}")
        if path == "/hooks" and m == "GET":
            assert q["teamId"] == ["7"]
            return httpx.Response(200, json={"hooks": list(self.hooks.values())})
        if path == "/hooks" and m == "POST":
            assert body["typeName"] == "gateway-webhook" and {"method", "headers", "stringify"} <= set(body)
            h = {"id": self._id(), "name": body["name"], "url": f"https://hook.test/{body['name']}"}
            self.hooks[h["id"]] = h
            return httpx.Response(200, json={"hook": h})
        if path.startswith("/hooks/") and m == "DELETE":
            self.hooks.pop(int(path.split("/")[2]))
            return httpx.Response(200, json={"hook": int(path.split("/")[2])})
        if path == "/data-structures" and m == "GET":
            return httpx.Response(200, json={"dataStructures": list(self.structures.values())})
        if path == "/data-structures" and m == "POST":
            assert body["strict"] is True and {f["name"] for f in body["spec"]} >= {"id", "decision", "token"}
            s = {"id": self._id(), "name": body["name"]}
            self.structures[s["id"]] = s
            return httpx.Response(200, json={"dataStructure": s})
        if path.startswith("/data-structures/") and m == "DELETE":
            self.structures.pop(int(path.split("/")[2]))
            return httpx.Response(200, json={"dataStructure": 1})
        if path == "/data-stores" and m == "GET":
            return httpx.Response(200, json={"dataStores": list(self.stores.values())})
        if path == "/data-stores" and m == "POST":
            assert body["datastructureId"] in self.structures and body["maxSizeMB"] >= 1
            s = {"id": self._id(), "name": body["name"]}
            self.stores[s["id"]] = s
            self.records[s["id"]] = {}
            return httpx.Response(200, json={"dataStore": s})
        if path == "/data-stores" and m == "DELETE":
            for i in body["ids"]:
                self.stores.pop(i)
            return httpx.Response(200, json={"dataStores": body["ids"]})
        if path.endswith("/data") and m == "GET":
            sid = int(path.split("/")[2])
            recs = [{"key": k, "data": v} for k, v in self.records[sid].items()]
            return httpx.Response(200, json={"records": recs, "count": len(recs), "pg": {}})
        if path.endswith("/data") and m == "POST":
            sid = int(path.split("/")[2])
            self.records[sid][body["key"]] = body["data"]
            return httpx.Response(200, json={"key": body["key"], "data": body["data"]})
        if path == "/scenarios" and m == "GET":
            return httpx.Response(200, json={"scenarios": list(self.scenarios.values())})
        if path == "/scenarios" and m == "POST":
            assert isinstance(body["blueprint"], str) and isinstance(body["scheduling"], str)
            s = {"id": self._id(), "name": json.loads(body["blueprint"])["name"]}
            self.scenarios[s["id"]] = s
            return httpx.Response(200, json={"scenario": s})
        if path.startswith("/scenarios/") and m == "DELETE":
            self.scenarios.pop(int(path.split("/")[2]))
            return httpx.Response(200, json={"scenario": 1})
        return httpx.Response(404, json={"message": f"no route {m} {path}"})


@pytest.fixture
def fake():
    return FakeMake()


def _client(fake):
    return MakeClient("tkn", "eu1.make.com", 7, http=httpx.Client(transport=httpx.MockTransport(fake)))


def test_base_url_normalizes_zone():
    assert base_url("eu1.make.com") == "https://eu1.make.com/api/v2"
    assert base_url("https://us2.make.com/") == "https://us2.make.com/api/v2"


def test_provision_idempotent(fake, tmp_path):
    c = _client(fake)
    s1 = provision.provision(c, state_path=tmp_path / "state.json")
    n_writes = len(fake.writes)
    s2 = provision.provision(c, state_path=tmp_path / "state.json")
    assert len(fake.writes) == n_writes, "second provision must not create anything"
    assert s1["hooks"] == s2["hooks"] and set(s1["hooks"]) == set(provision.HOOK_NAMES)
    assert s1["data_store_id"] == s2["data_store_id"]
    assert len(fake.hooks) == 3 and len(fake.stores) == 1 and len(fake.structures) == 1
    # Unverified blueprints are skipped, not uploaded with guessed module ids.
    assert s1["scenarios_skipped"] and not fake.scenarios
    assert json.loads((tmp_path / "state.json").read_text())["data_store_id"] == s1["data_store_id"]


def test_provision_uploads_verified_blueprint(fake, tmp_path, monkeypatch):
    bp = {"name": "immunenet-test-scenario", "flow": [], "metadata": {}}
    monkeypatch.setattr(provision, "load_blueprints",
                        lambda include_unverified=False: {"immunenet-test-scenario": bp})
    c = _client(fake)
    s = provision.provision(c, state_path=tmp_path / "s.json")
    s2 = provision.provision(c, state_path=tmp_path / "s.json")
    assert len(fake.scenarios) == 1 and s["scenarios"] == s2["scenarios"]


def test_teardown_removes_everything(fake, tmp_path):
    c = _client(fake)
    provision.provision(c, state_path=tmp_path / "state.json")
    fake.scenarios[999] = {"id": 999, "name": "immunenet-escalation"}
    fake.scenarios[998] = {"id": 998, "name": "someone-else"}
    teardown.teardown(c, state_path=tmp_path / "state.json")
    assert not fake.hooks and not fake.stores and not fake.structures
    assert list(fake.scenarios) == [998], "only immunenet-* scenarios are removed"
    assert not (tmp_path / "state.json").exists()


def test_find_record_and_channel_reader(fake, tmp_path):
    c = _client(fake)
    st = provision.provision(c, state_path=tmp_path / "state.json")
    c.create_record(st["data_store_id"], "req-1", {"id": "req-1", "decision": "deny", "token": "t"})
    assert c.find_record(st["data_store_id"], "req-1")["decision"] == "deny"
    assert c.find_record(st["data_store_id"], "missing") is None


def test_api_error_raises(fake):
    c = _client(fake)
    with pytest.raises(MakeAPIError):
        c._req("GET", "/nope")


def test_main_without_keys_exits_zero(capsys, monkeypatch):
    monkeypatch.setattr(provision, "load_make_env", lambda: None)
    assert provision.main([]) == 0
    assert "Make keys absent; skipping (CLI channel is default)" in capsys.readouterr().out


def test_build_channel_defaults():
    assert isinstance(build_channel("simulated"), SimulatedHuman)
    assert build_channel("cli").name == "cli"
    with pytest.raises(RuntimeError):
        build_channel("make", env={}, state={})


def test_build_make_channel_from_state(fake, tmp_path):
    c = _client(fake)
    st = provision.provision(c, state_path=tmp_path / "state.json")
    ch = build_channel("make", env={"ESCALATION_HMAC_SECRET": "x" * 32, "CANARY_SECRET": "c" * 16},
                       state=st, client=c)
    assert isinstance(ch, MakeChannel) and ch.webhook_url.endswith("immunenet-escalation-in")
    assert ch.decision_url.endswith("immunenet-decision-in")


def test_blueprints_are_marked_unverified():
    bps = provision.load_blueprints(include_unverified=True)
    assert set(bps) >= {"immunenet-escalation", "immunenet-decision", "immunenet-alerts"}
    assert all(b.get("_status") == "UNVERIFIED_TEMPLATE" for b in bps.values())
