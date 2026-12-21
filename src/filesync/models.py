"""Core data models for the File Sync Platform."""
from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict


@dataclass
class ChunkRef:
    index: int
    hash: str
    size: int

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(index=int(d["index"]), hash=str(d["hash"]), size=int(d["size"]))


@dataclass
class FileEntry:
    """One file in a scanned tree. ``path`` is relative, POSIX-style."""

    path: str
    size: int
    mtime: float
    hash: str
    chunks: list = field(default_factory=list)  # list[ChunkRef]

    def to_dict(self):
        return {
            "path": self.path,
            "size": self.size,
            "mtime": self.mtime,
            "hash": self.hash,
            "chunks": [c.to_dict() if isinstance(c, ChunkRef) else c for c in self.chunks],
        }

    @classmethod
    def from_dict(cls, d):
        return cls(
            path=str(d["path"]),
            size=int(d["size"]),
            mtime=float(d.get("mtime", 0.0)),
            hash=str(d["hash"]),
            chunks=[ChunkRef.from_dict(c) for c in d.get("chunks", [])],
        )

    @property
    def name(self):
        return self.path.rsplit("/", 1)[-1]

    @property
    def extension(self):
        n = self.name
        return n.rsplit(".", 1)[-1].lower() if "." in n else ""


@dataclass
class Conflict:
    path: str
    kind: str  # both-modified | modify-delete | delete-modify | both-added
    local_hash: str = ""
    remote_hash: str = ""
    base_hash: str = ""
    local_mtime: float = 0.0
    remote_mtime: float = 0.0

    def to_dict(self):
        return asdict(self)


@dataclass
class Snapshot:
    id: str
    label: str
    created_at: float
    file_count: int
    total_bytes: int
    manifest_path: str = ""

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: d[k] for k in
                      ("id", "label", "created_at", "file_count", "total_bytes", "manifest_path")
                      if k in d})


@dataclass
class SyncJob:
    id: str
    name: str
    source: str
    target: str
    delete_orphans: bool = False
    dry_run: bool = False
    created_at: float = field(default_factory=time.time)
    last_status: str = "never-run"
    run_count: int = 0

    def to_dict(self):
        return asdict(self)
