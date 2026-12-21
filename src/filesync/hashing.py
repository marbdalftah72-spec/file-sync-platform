"""SHA-256 hashing helpers."""
from __future__ import annotations

import hashlib
from pathlib import Path

BLOCK = 65536


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str, encoding: str = "utf-8") -> str:
    return sha256_bytes(text.encode(encoding))


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(BLOCK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def short_hash(full: str, length: int = 12) -> str:
    if length <= 0:
        raise ValueError("length must be positive")
    return full[:length]


def verify_bytes(data: bytes, expected: str) -> bool:
    return sha256_bytes(data) == expected.lower()


def verify_file(path, expected: str) -> bool:
    return Path(path).is_file() and sha256_file(path) == expected.lower()


def is_valid_hash(value) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(c in "0123456789abcdef" for c in value.lower())
    )
