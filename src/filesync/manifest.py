"""JSON manifests describing a directory tree."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .models import FileEntry
from .scanner import scan_directory, total_bytes
from .validation import require_valid, validate_manifest_dict

MANIFEST_VERSION = 1


class Manifest:
    def __init__(self, entries=None, root="", created_at=None):
        self.entries = {e.path: e for e in (entries or [])}
        self.root = str(root)
        self.created_at = created_at if created_at is not None else time.time()

    def __len__(self):
        return len(self.entries)

    def __contains__(self, path):
        return path in self.entries

    def get(self, path):
        return self.entries.get(path)

    def paths(self):
        return sorted(self.entries)

    @property
    def total_bytes(self):
        return total_bytes(self.entries.values())

    def add(self, entry):
        self.entries[entry.path] = entry
        return self

    def remove(self, path):
        return self.entries.pop(path, None)

    def to_dict(self):
        return {
            "version": MANIFEST_VERSION,
            "root": self.root,
            "created_at": self.created_at,
            "file_count": len(self),
            "total_bytes": self.total_bytes,
            "entries": [self.entries[p].to_dict() for p in self.paths()],
        }

    @classmethod
    def from_dict(cls, d, validate=True):
        if validate:
            require_valid(validate_manifest_dict(d))
        return cls(
            entries=[FileEntry.from_dict(e) for e in d.get("entries", [])],
            root=d.get("root", ""), created_at=d.get("created_at"),
        )

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(self.to_dict(), indent=2, sort_keys=True),
                               encoding="utf-8")
        return str(path)

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def summary(self):
        return {"file_count": len(self), "total_bytes": self.total_bytes,
                "root": self.root, "created_at": self.created_at}


def build_manifest(root, ignore=None, chunk_size=65536) -> Manifest:
    return Manifest(scan_directory(root, ignore=ignore, chunk_size=chunk_size), root=str(root))
