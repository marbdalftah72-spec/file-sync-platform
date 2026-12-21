"""Sync configuration."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .validation import require_valid, validate_config_dict


@dataclass
class SyncConfig:
    source: str
    target: str
    chunk_size: int = 65536
    ignore: list = field(default_factory=list)
    delete_orphans: bool = False
    dry_run: bool = False
    compress: bool = False
    verify: bool = True

    def validate(self):
        require_valid(validate_config_dict(self.to_dict()))
        return self

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        require_valid(validate_config_dict(d))
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})

    def save(self, path):
        self.validate()
        Path(path).write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return str(path)

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
