"""Fixed-size content chunking."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .hashing import sha256_bytes
from .models import ChunkRef

DEFAULT_CHUNK_SIZE = 65536


@dataclass
class Chunk:
    index: int
    hash: str
    data: bytes

    @property
    def size(self):
        return len(self.data)

    def ref(self) -> ChunkRef:
        return ChunkRef(index=self.index, hash=self.hash, size=len(self.data))


def _check(size):
    if not isinstance(size, int) or size <= 0:
        raise ValueError("chunk size must be a positive int")


def split_bytes(data: bytes, chunk_size: int = DEFAULT_CHUNK_SIZE) -> list:
    _check(chunk_size)
    return [
        Chunk(i // chunk_size, sha256_bytes(data[i:i + chunk_size]), data[i:i + chunk_size])
        for i in range(0, len(data), chunk_size)
    ]


def chunk_refs(data: bytes, chunk_size: int = DEFAULT_CHUNK_SIZE) -> list:
    return [c.ref() for c in split_bytes(data, chunk_size)]


def chunk_file(path, chunk_size: int = DEFAULT_CHUNK_SIZE) -> list:
    _check(chunk_size)
    chunks, index = [], 0
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk_size)
            if not block:
                break
            chunks.append(Chunk(index, sha256_bytes(block), block))
            index += 1
    return chunks


def chunk_file_refs(path, chunk_size: int = DEFAULT_CHUNK_SIZE) -> list:
    return [c.ref() for c in chunk_file(path, chunk_size)]


def reassemble(chunks) -> bytes:
    return b"".join(c.data for c in sorted(chunks, key=lambda c: c.index))


def expected_chunk_count(size: int, chunk_size: int = DEFAULT_CHUNK_SIZE) -> int:
    _check(chunk_size)
    if size < 0:
        raise ValueError("size must be >= 0")
    return (size + chunk_size - 1) // chunk_size if size else 0


def changed_chunks(old_refs, new_refs) -> list:
    """Indexes whose hash differs between two ref lists (incl. added)."""
    old = {r.index: r.hash for r in old_refs}
    return [r.index for r in new_refs if old.get(r.index) != r.hash]
