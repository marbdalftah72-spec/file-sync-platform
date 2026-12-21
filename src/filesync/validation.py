"""Input validation and path safety."""
from __future__ import annotations

from pathlib import Path, PurePosixPath

from .hashing import is_valid_hash


class ValidationError(ValueError):
    pass


def ensure_relative(path: str) -> str:
    """Return a normalized relative POSIX path or raise ValidationError."""
    if not path or not isinstance(path, str):
        raise ValidationError("path must be a non-empty string")
    p = PurePosixPath(path.replace("\\", "/"))
    if p.is_absolute():
        raise ValidationError(f"absolute paths are not allowed: {path!r}")
    if any(part == ".." for part in p.parts):
        raise ValidationError(f"path traversal is not allowed: {path!r}")
    cleaned = "/".join(part for part in p.parts if part not in (".", ""))
    if not cleaned:
        raise ValidationError("path must name a file")
    return cleaned


def safe_join(root, rel_path: str) -> Path:
    rel = ensure_relative(rel_path)
    root_p = Path(root).resolve()
    dest = (root_p / rel).resolve()
    if root_p != dest and root_p not in dest.parents:
        raise ValidationError(f"path escapes root: {rel_path!r}")
    return dest


def validate_config_dict(d) -> list:
    errors = []
    if not isinstance(d, dict):
        return ["config must be an object"]
    for key in ("source", "target"):
        if not d.get(key) or not isinstance(d.get(key), str):
            errors.append(f"{key} is required and must be a string")
    if d.get("source") and d.get("source") == d.get("target"):
        errors.append("source and target must differ")
    cs = d.get("chunk_size", 65536)
    if not isinstance(cs, int) or cs <= 0:
        errors.append("chunk_size must be a positive int")
    if "ignore" in d and not isinstance(d["ignore"], list):
        errors.append("ignore must be a list of patterns")
    for key in ("delete_orphans", "dry_run", "compress", "verify"):
        if key in d and not isinstance(d[key], bool):
            errors.append(f"{key} must be a boolean")
    return errors


def validate_manifest_dict(d) -> list:
    errors = []
    if not isinstance(d, dict):
        return ["manifest must be an object"]
    entries = d.get("entries")
    if not isinstance(entries, list):
        return ["manifest.entries must be a list"]
    seen = set()
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            errors.append(f"entries[{i}] must be an object")
            continue
        try:
            path = ensure_relative(e.get("path", ""))
            if path in seen:
                errors.append(f"duplicate path: {path}")
            seen.add(path)
        except ValidationError as exc:
            errors.append(f"entries[{i}]: {exc}")
        if not is_valid_hash(e.get("hash", "")):
            errors.append(f"entries[{i}] has an invalid hash")
        if not isinstance(e.get("size"), int) or e.get("size", -1) < 0:
            errors.append(f"entries[{i}] size must be a non-negative int")
    return errors


def require_valid(errors):
    if errors:
        raise ValidationError("; ".join(errors))
    return True
