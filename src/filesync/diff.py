"""Manifest diffing and sync planning."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DiffResult:
    added: list = field(default_factory=list)       # in source, not target
    modified: list = field(default_factory=list)    # in both, hash differs
    deleted: list = field(default_factory=list)     # in target, not source
    unchanged: list = field(default_factory=list)

    @property
    def changed(self):
        return sorted(self.added + self.modified)

    @property
    def is_identical(self):
        return not (self.added or self.modified or self.deleted)

    def counts(self):
        return {"added": len(self.added), "modified": len(self.modified),
                "deleted": len(self.deleted), "unchanged": len(self.unchanged)}

    def to_dict(self):
        return {**self.counts(), "added_paths": self.added,
                "modified_paths": self.modified, "deleted_paths": self.deleted,
                "unchanged_paths": self.unchanged, "identical": self.is_identical}


def diff_manifests(source, target) -> DiffResult:
    """Changes needed to make ``target`` match ``source``."""
    result = DiffResult()
    for path in source.paths():
        other = target.get(path)
        if other is None:
            result.added.append(path)
        elif other.hash != source.get(path).hash:
            result.modified.append(path)
        else:
            result.unchanged.append(path)
    for path in target.paths():
        if path not in source:
            result.deleted.append(path)
    return result


@dataclass
class SyncPlan:
    copy: list = field(default_factory=list)
    delete: list = field(default_factory=list)
    skip: list = field(default_factory=list)
    bytes_to_copy: int = 0

    def to_dict(self):
        return {"copy": self.copy, "delete": self.delete, "skip": self.skip,
                "bytes_to_copy": self.bytes_to_copy,
                "files_to_copy": len(self.copy), "files_to_delete": len(self.delete)}


def plan_sync(source, target, delete_orphans=False) -> SyncPlan:
    diff = diff_manifests(source, target)
    return SyncPlan(
        copy=diff.changed,
        delete=list(diff.deleted) if delete_orphans else [],
        skip=list(diff.unchanged),
        bytes_to_copy=sum(source.get(p).size for p in diff.changed),
    )
