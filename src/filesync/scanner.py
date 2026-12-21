"""Directory scanning into FileEntry records."""
from __future__ import annotations

import os
from pathlib import Path

from .chunking import DEFAULT_CHUNK_SIZE, chunk_file_refs
from .filters import IgnoreRules
from .hashing import sha256_file
from .models import FileEntry


def scan_file(root, full_path, chunk_size=DEFAULT_CHUNK_SIZE) -> FileEntry:
    root, full = Path(root), Path(full_path)
    rel = full.relative_to(root).as_posix()
    st = full.stat()
    return FileEntry(
        path=rel, size=st.st_size, mtime=st.st_mtime,
        hash=sha256_file(full), chunks=chunk_file_refs(full, chunk_size),
    )


def scan_directory(root, ignore=None, chunk_size=DEFAULT_CHUNK_SIZE) -> list:
    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(f"source does not exist: {root}")
    if root.is_file():
        raise NotADirectoryError(f"expected a directory: {root}")
    rules = ignore if isinstance(ignore, IgnoreRules) else IgnoreRules(ignore)
    entries = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        dirnames[:] = sorted(
            d for d in dirnames
            if not rules.should_ignore(d if rel_dir == "." else f"{rel_dir}/{d}")
        )
        for name in sorted(filenames):
            rel = name if rel_dir == "." else f"{rel_dir}/{name}"
            if rules.should_ignore(rel):
                continue
            entries.append(scan_file(root, Path(dirpath) / name, chunk_size))
    return sorted(entries, key=lambda e: e.path)


def total_bytes(entries) -> int:
    return sum(e.size for e in entries)


def extension_stats(entries) -> dict:
    stats = {}
    for e in entries:
        ext = e.extension or "(none)"
        bucket = stats.setdefault(ext, {"count": 0, "bytes": 0})
        bucket["count"] += 1
        bucket["bytes"] += e.size
    return dict(sorted(stats.items()))
