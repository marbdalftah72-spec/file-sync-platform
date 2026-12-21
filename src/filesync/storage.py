"""Content-addressed local blob vault (two-level fan-out by hash)."""
from __future__ import annotations

from pathlib import Path

from .hashing import is_valid_hash, sha256_bytes
from .validation import ValidationError


class LocalVault:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, blob_hash):
        if not is_valid_hash(blob_hash):
            raise ValidationError(f"invalid blob hash: {blob_hash!r}")
        return self.root / blob_hash[:2] / blob_hash

    def put(self, data: bytes) -> str:
        h = sha256_bytes(data)
        dest = self._path(h)
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        return h

    def put_verified(self, data: bytes, expected_hash: str) -> str:
        if sha256_bytes(data) != expected_hash.lower():
            raise ValidationError("data does not match expected hash")
        return self.put(data)

    def get(self, blob_hash) -> bytes:
        p = self._path(blob_hash)
        if not p.is_file():
            raise KeyError(f"blob not found: {blob_hash}")
        return p.read_bytes()

    def has(self, blob_hash) -> bool:
        return is_valid_hash(blob_hash) and self._path(blob_hash).is_file()

    def delete(self, blob_hash) -> bool:
        p = self._path(blob_hash)
        if p.is_file():
            p.unlink()
            return True
        return False

    def list_blobs(self):
        return sorted(p.name for p in self.root.rglob("*") if p.is_file())

    def stats(self):
        blobs = [p for p in self.root.rglob("*") if p.is_file()]
        return {"blob_count": len(blobs),
                "total_bytes": sum(p.stat().st_size for p in blobs)}
