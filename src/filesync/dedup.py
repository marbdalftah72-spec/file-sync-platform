"""Chunk-level deduplication index."""
from __future__ import annotations


class DedupIndex:
    def __init__(self):
        self._chunks = {}       # hash -> size
        self._references = 0
        self._logical_bytes = 0

    def add_chunk(self, chunk_hash: str, size: int) -> bool:
        """Register a chunk; return True if it is new (not a duplicate)."""
        self._references += 1
        self._logical_bytes += size
        if chunk_hash in self._chunks:
            return False
        self._chunks[chunk_hash] = size
        return True

    def add_entry(self, entry) -> int:
        return sum(1 for c in entry.chunks if self.add_chunk(c.hash, c.size))

    def add_manifest(self, manifest) -> int:
        return sum(self.add_entry(manifest.get(p)) for p in manifest.paths())

    def has(self, chunk_hash):
        return chunk_hash in self._chunks

    @property
    def unique_chunks(self):
        return len(self._chunks)

    @property
    def stored_bytes(self):
        return sum(self._chunks.values())

    def stats(self):
        logical = self._logical_bytes
        stored = self.stored_bytes
        return {
            "references": self._references,
            "unique_chunks": self.unique_chunks,
            "duplicate_chunks": self._references - self.unique_chunks,
            "logical_bytes": logical,
            "stored_bytes": stored,
            "saved_bytes": logical - stored,
            "dedup_ratio": (stored / logical) if logical else 1.0,
        }
