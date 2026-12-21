"""zlib payload compression."""
from __future__ import annotations

import zlib


def compress_bytes(data: bytes, level: int = 6) -> bytes:
    if not 0 <= level <= 9:
        raise ValueError("level must be 0..9")
    return zlib.compress(data, level)


def decompress_bytes(data: bytes) -> bytes:
    return zlib.decompress(data)


def compression_ratio(data: bytes, level: int = 6) -> float:
    """Compressed/original; 1.0 for empty input, <1 when it shrinks."""
    if not data:
        return 1.0
    return len(compress_bytes(data, level)) / len(data)


def maybe_compress(data: bytes, threshold: float = 0.95):
    """Return (payload, was_compressed); keep raw if it barely shrinks."""
    packed = compress_bytes(data)
    if data and len(packed) <= len(data) * threshold:
        return packed, True
    return data, False


def savings_report(samples) -> dict:
    original = sum(len(s) for s in samples)
    packed = sum(len(compress_bytes(s)) for s in samples)
    return {"original_bytes": original, "compressed_bytes": packed,
            "saved_bytes": original - packed,
            "ratio": (packed / original) if original else 1.0}
