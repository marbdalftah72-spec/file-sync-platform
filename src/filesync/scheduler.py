"""Interval scheduling helpers (pure functions, no daemon)."""
from __future__ import annotations

import time
from dataclasses import dataclass

_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def parse_interval(text: str) -> float:
    """Parse '30s', '15m', '2h', '1d', or a bare number of seconds."""
    if isinstance(text, (int, float)):
        value = float(text)
    else:
        s = str(text).strip().lower()
        if not s:
            raise ValueError("empty interval")
        if s[-1] in _UNITS:
            value = float(s[:-1]) * _UNITS[s[-1]]
        else:
            value = float(s)
    if value <= 0:
        raise ValueError("interval must be positive")
    return value


@dataclass
class IntervalSchedule:
    interval_seconds: float
    last_run: float = 0.0

    @classmethod
    def from_text(cls, text, last_run=0.0):
        return cls(parse_interval(text), last_run)

    def next_run(self, now=None):
        if not self.last_run:
            return now if now is not None else time.time()
        return self.last_run + self.interval_seconds

    def is_due(self, now=None):
        now = time.time() if now is None else now
        return now >= self.next_run(now)

    def seconds_until_due(self, now=None):
        now = time.time() if now is None else now
        return max(0.0, self.next_run(now) - now)

    def mark_run(self, when=None):
        self.last_run = time.time() if when is None else when
        return self.last_run

    def runs_between(self, start, end):
        """How many scheduled runs fall in [start, end) after last_run."""
        if end <= start:
            return 0
        first = self.next_run(start)
        if first >= end:
            return 0
        return int((end - first) // self.interval_seconds) + 1
