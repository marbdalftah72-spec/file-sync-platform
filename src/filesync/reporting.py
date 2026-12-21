"""Sync reports: dict / text / Markdown renderings."""
from __future__ import annotations

import time
from dataclasses import dataclass, field


def human_bytes(n: int) -> str:
    value = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024


@dataclass
class SyncReport:
    source: str
    target: str
    copied: list = field(default_factory=list)
    deleted: list = field(default_factory=list)
    skipped: list = field(default_factory=list)
    bytes_copied: int = 0
    dry_run: bool = False
    verified: bool = False
    started_at: float = field(default_factory=time.time)
    duration_seconds: float = 0.0
    errors: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors

    @property
    def files_copied(self):
        return len(self.copied)

    def counts(self):
        return {"copied": len(self.copied), "deleted": len(self.deleted),
                "skipped": len(self.skipped), "errors": len(self.errors)}

    def to_dict(self):
        return {
            "source": self.source, "target": self.target,
            "copied": self.copied, "deleted": self.deleted, "skipped": self.skipped,
            "bytes_copied": self.bytes_copied, "dry_run": self.dry_run,
            "verified": self.verified, "ok": self.ok, "counts": self.counts(),
            "duration_seconds": round(self.duration_seconds, 6),
            "errors": self.errors,
        }

    def to_text(self):
        mode = " (dry-run)" if self.dry_run else ""
        lines = [
            f"Sync{mode}: {self.source} -> {self.target}",
            f"  copied:  {len(self.copied)} file(s), {human_bytes(self.bytes_copied)}",
            f"  deleted: {len(self.deleted)} file(s)",
            f"  skipped: {len(self.skipped)} unchanged file(s)",
            f"  verified: {'yes' if self.verified else 'no'}  errors: {len(self.errors)}",
        ]
        lines += [f"  ERROR: {e}" for e in self.errors]
        return "\n".join(lines)

    def to_markdown(self):
        rows = "\n".join(f"| {k} | {v} |" for k, v in self.counts().items())
        return (f"# Sync report\n\n`{self.source}` -> `{self.target}`"
                f"{' (dry-run)' if self.dry_run else ''}\n\n"
                f"| metric | count |\n|---|---|\n{rows}\n\n"
                f"Bytes copied: {human_bytes(self.bytes_copied)}; "
                f"verified: {self.verified}; ok: {self.ok}.\n")
