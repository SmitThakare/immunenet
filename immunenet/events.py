"""Append-only JSONL event log; every event carries run_id."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any


class EventLog:
    def __init__(self, path: Path | None, run_id: str):
        self.path = path
        self.run_id = run_id
        self.events: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, type_: str, **fields: Any) -> dict[str, Any]:
        ev = {"ts": time.time(), "run_id": self.run_id, "type": type_, **fields}
        with self._lock:
            self.events.append(ev)
            if self.path is not None:
                with self.path.open("a") as f:
                    f.write(json.dumps(ev, default=str) + "\n")
        return ev

    def of_type(self, type_: str) -> list[dict[str, Any]]:
        return [e for e in self.events if e["type"] == type_]
