"""Append-only audit event log (in memory + optional JSONL file)."""
from __future__ import annotations

import json
import time
from pathlib import Path


class EventLog:
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self._events = []
        if self.path and self.path.is_file():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._events.append(json.loads(line))

    def record(self, kind: str, message: str = "", **details) -> dict:
        event = {"ts": time.time(), "kind": kind, "message": message, "details": details}
        self._events.append(event)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(event) + "\n")
        return event

    def all(self):
        return list(self._events)

    def filter(self, kind=None, since=None):
        out = self._events
        if kind is not None:
            out = [e for e in out if e["kind"] == kind]
        if since is not None:
            out = [e for e in out if e["ts"] >= since]
        return list(out)

    def kinds(self):
        counts = {}
        for e in self._events:
            counts[e["kind"]] = counts.get(e["kind"], 0) + 1
        return counts

    def __len__(self):
        return len(self._events)
