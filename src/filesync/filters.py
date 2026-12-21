"""Ignore-rule filtering (glob patterns, gitignore-flavoured subset)."""
from __future__ import annotations

import fnmatch

DEFAULT_IGNORES = ["__pycache__", "*.pyc", ".git", ".DS_Store", "*.tmp", "*.swp"]


class IgnoreRules:
    def __init__(self, patterns=None, use_defaults=True):
        self.patterns = list(DEFAULT_IGNORES) if use_defaults else []
        if patterns:
            self.patterns.extend(patterns)

    def add(self, pattern):
        if pattern and pattern not in self.patterns:
            self.patterns.append(pattern)
        return self

    def should_ignore(self, rel_path: str) -> bool:
        rel = rel_path.replace("\\", "/").strip("/")
        if not rel:
            return False
        parts = rel.split("/")
        for pat in self.patterns:
            p = pat.strip("/")
            if not p:
                continue
            if fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(parts[-1], p):
                return True
            if any(fnmatch.fnmatch(part, p) for part in parts):
                return True
            if "/" in p and (rel == p or rel.startswith(p + "/")):
                return True
        return False

    def filter_paths(self, paths):
        return [p for p in paths if not self.should_ignore(p)]

    def to_list(self):
        return list(self.patterns)

    @classmethod
    def from_lines(cls, text, use_defaults=True):
        pats = [ln.strip() for ln in text.splitlines()
                if ln.strip() and not ln.strip().startswith("#")]
        return cls(pats, use_defaults=use_defaults)
