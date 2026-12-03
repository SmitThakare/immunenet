"""Thin Make API v2 client. Endpoints and bodies follow the public reference
(https://developers.make.com/api-documentation/api-reference: Hooks, Data Structures, Data Stores, Data,
Scenarios). Auth: `Authorization: Token <token>`; base `https://{zone}/api/v2`.
"""
from __future__ import annotations

import json
from typing import Any

import httpx


class MakeAPIError(RuntimeError):
    pass


def base_url(zone: str) -> str:
    z = zone.strip().rstrip("/")
    if not z.startswith("http"):
        z = "https://" + z
    return z + "/api/v2"


class MakeClient:
    def __init__(self, token: str, zone: str, team_id: int | str, http: httpx.Client | None = None):
        self.base = base_url(zone)
        self.team_id = int(team_id)
        self.http = http or httpx.Client(timeout=30)
        self.headers = {"Authorization": f"Token {token}", "Content-Type": "application/json"}

    def _req(self, method: str, path: str, *, params: dict | None = None, body: Any = None) -> dict:
        r = self.http.request(method, self.base + path, params=params, headers=self.headers,
                              content=json.dumps(body) if body is not None else None)
        if r.status_code >= 400:
            raise MakeAPIError(f"{method} {path} -> {r.status_code}: {r.text[:300]}")
        return r.json() if r.content else {}

    # ---- hooks ----
    def list_hooks(self) -> list[dict]:
        return self._req("GET", "/hooks", params={"teamId": self.team_id, "typeName": "gateway-webhook"})["hooks"]

    def create_hook(self, name: str) -> dict:
        return self._req("POST", "/hooks", body={"name": name, "teamId": str(self.team_id),
                                                 "typeName": "gateway-webhook", "method": True,
                                                 "headers": True, "stringify": False})["hook"]

    def delete_hook(self, hook_id: int) -> None:
        self._req("DELETE", f"/hooks/{hook_id}", params={"confirmed": "true"})

    # ---- data structures ----
    def list_data_structures(self) -> list[dict]:
        return self._req("GET", "/data-structures", params={"teamId": self.team_id})["dataStructures"]

    def create_data_structure(self, name: str, spec: list[dict]) -> dict:
        return self._req("POST", "/data-structures", body={"teamId": self.team_id, "name": name, "strict": True,
                                                           "spec": spec})["dataStructure"]

    def delete_data_structure(self, ds_id: int) -> None:
        self._req("DELETE", f"/data-structures/{ds_id}", params={"confirmed": "true"})

    # ---- data stores ----
    def list_data_stores(self) -> list[dict]:
        return self._req("GET", "/data-stores", params={"teamId": self.team_id})["dataStores"]

    def create_data_store(self, name: str, datastructure_id: int, max_size_mb: int = 1) -> dict:
        return self._req("POST", "/data-stores", body={"name": name, "teamId": self.team_id,
                                                       "datastructureId": datastructure_id,
                                                       "maxSizeMB": max_size_mb})["dataStore"]

    def delete_data_stores(self, ids: list[int]) -> None:
        self._req("DELETE", "/data-stores", params={"teamId": self.team_id, "confirmed": "true"},
                  body={"ids": ids})

    # ---- records ----
    def list_records(self, store_id: int, limit: int = 100, offset: int = 0) -> list[dict]:
        return self._req("GET", f"/data-stores/{store_id}/data",
                         params={"pg[limit]": limit, "pg[offset]": offset})["records"]

    def create_record(self, store_id: int, key: str, data: dict) -> dict:
        return self._req("POST", f"/data-stores/{store_id}/data", body={"key": key, "data": data})

    def find_record(self, store_id: int, key: str, page: int = 100, max_pages: int = 20) -> dict | None:
        for i in range(max_pages):
            recs = self.list_records(store_id, limit=page, offset=i * page)
            for r in recs:
                if r.get("key") == key:
                    return r.get("data")
            if len(recs) < page:
                return None
        return None

    # ---- scenarios ----
    def list_scenarios(self) -> list[dict]:
        return self._req("GET", "/scenarios", params={"teamId": self.team_id})["scenarios"]

    def create_scenario(self, blueprint: dict, scheduling: dict | None = None) -> dict:
        return self._req("POST", "/scenarios", params={"confirmed": "true"},
                         body={"blueprint": json.dumps(blueprint), "teamId": self.team_id,
                               "scheduling": json.dumps(scheduling or {"type": "immediately"})})["scenario"]

    def delete_scenario(self, scenario_id: int) -> None:
        self._req("DELETE", f"/scenarios/{scenario_id}")
