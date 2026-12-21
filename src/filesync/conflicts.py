"""Three-way conflict detection and resolution strategies."""
from __future__ import annotations

from pathlib import PurePosixPath

from .models import Conflict

STRATEGIES = ("keep-local", "keep-remote", "keep-newer", "keep-both")


def detect_conflicts(base, local, remote) -> list:
    """Paths changed on both sides relative to ``base`` in incompatible ways."""
    conflicts = []
    all_paths = sorted(set(base.paths()) | set(local.paths()) | set(remote.paths()))
    for path in all_paths:
        b, l, r = base.get(path), local.get(path), remote.get(path)
        bh = b.hash if b else None
        lh = l.hash if l else None
        rh = r.hash if r else None
        if lh == rh:
            continue  # sides agree (including both deleted / both same edit)
        local_changed, remote_changed = lh != bh, rh != bh
        if not (local_changed and remote_changed):
            continue
        if b is None:
            kind = "both-added"
        elif l is None:
            kind = "delete-modify"
        elif r is None:
            kind = "modify-delete"
        else:
            kind = "both-modified"
        conflicts.append(Conflict(
            path=path, kind=kind, local_hash=lh or "", remote_hash=rh or "",
            base_hash=bh or "", local_mtime=l.mtime if l else 0.0,
            remote_mtime=r.mtime if r else 0.0))
    return conflicts


def conflict_copy_name(path: str, label: str = "conflict") -> str:
    p = PurePosixPath(path)
    stem, suffix = p.stem, p.suffix
    name = f"{stem}.{label}{suffix}" if suffix else f"{stem}.{label}"
    return str(p.parent / name) if str(p.parent) != "." else name


def resolve_conflict(conflict: Conflict, strategy: str) -> dict:
    """Return {action, winner, extra_copy} for a conflict under a strategy."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r}; choose from {STRATEGIES}")
    if strategy == "keep-local":
        return {"path": conflict.path, "action": "keep", "winner": "local", "extra_copy": None}
    if strategy == "keep-remote":
        return {"path": conflict.path, "action": "keep", "winner": "remote", "extra_copy": None}
    if strategy == "keep-newer":
        winner = "local" if conflict.local_mtime >= conflict.remote_mtime else "remote"
        return {"path": conflict.path, "action": "keep", "winner": winner, "extra_copy": None}
    return {"path": conflict.path, "action": "keep-both", "winner": "local",
            "extra_copy": conflict_copy_name(conflict.path)}


def resolve_all(conflicts, strategy):
    return [resolve_conflict(c, strategy) for c in conflicts]
