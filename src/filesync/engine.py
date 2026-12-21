"""The sync engine: plan, copy, delete orphans, verify."""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

from .config import SyncConfig
from .diff import diff_manifests, plan_sync
from .events import EventLog
from .manifest import Manifest, build_manifest
from .reporting import SyncReport
from .validation import safe_join


class SyncEngine:
    def __init__(self, config: SyncConfig, event_log=None, database=None):
        self.config = config.validate()
        self.events = event_log or EventLog()
        self.database = database

    # -- introspection -------------------------------------------------
    def source_manifest(self) -> Manifest:
        return build_manifest(self.config.source, ignore=self.config.ignore,
                              chunk_size=self.config.chunk_size)

    def target_manifest(self) -> Manifest:
        target = Path(self.config.target)
        if not target.exists():
            return Manifest([], root=str(target))
        return build_manifest(target, ignore=self.config.ignore,
                              chunk_size=self.config.chunk_size)

    def plan(self):
        return plan_sync(self.source_manifest(), self.target_manifest(),
                         delete_orphans=self.config.delete_orphans)

    def diff(self):
        return diff_manifests(self.source_manifest(), self.target_manifest())

    def verify(self) -> bool:
        return self.diff().is_identical

    # -- execution -----------------------------------------------------
    def sync(self) -> SyncReport:
        cfg = self.config
        started = time.time()
        report = SyncReport(source=str(cfg.source), target=str(cfg.target),
                            dry_run=cfg.dry_run, started_at=started)
        source_m = self.source_manifest()
        target_m = self.target_manifest()
        plan = plan_sync(source_m, target_m, delete_orphans=cfg.delete_orphans)
        report.skipped = list(plan.skip)
        self.events.record("sync.started", f"{cfg.source} -> {cfg.target}",
                           dry_run=cfg.dry_run, planned=len(plan.copy))

        if not cfg.dry_run:
            Path(cfg.target).mkdir(parents=True, exist_ok=True)
        for rel in plan.copy:
            entry = source_m.get(rel)
            try:
                if not cfg.dry_run:
                    dest = safe_join(cfg.target, rel)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(safe_join(cfg.source, rel), dest)
                report.copied.append(rel)
                report.bytes_copied += entry.size
            except OSError as exc:
                report.errors.append(f"copy {rel}: {exc}")
        for rel in plan.delete:
            try:
                if not cfg.dry_run:
                    safe_join(cfg.target, rel).unlink(missing_ok=True)
                report.deleted.append(rel)
            except OSError as exc:
                report.errors.append(f"delete {rel}: {exc}")
        if not cfg.dry_run and cfg.delete_orphans:
            self._prune_empty_dirs(Path(cfg.target))

        report.duration_seconds = time.time() - started
        if cfg.verify and not cfg.dry_run and not report.errors:
            report.verified = self.verify() if cfg.delete_orphans else self._subset_ok(source_m)
        self.events.record("sync.finished", report.to_text().splitlines()[0],
                           copied=len(report.copied), deleted=len(report.deleted),
                           ok=report.ok)
        if self.database is not None:
            run_id = self.database.record_run(report)
            for rel in report.copied:
                e = source_m.get(rel)
                self.database.record_file(run_id, rel, "copy", e.size, e.hash)
            for rel in report.deleted:
                self.database.record_file(run_id, rel, "delete")
        return report

    def _subset_ok(self, source_m) -> bool:
        """Every source file exists in target with the same hash."""
        target_m = self.target_manifest()
        return all(target_m.get(p) is not None and target_m.get(p).hash == source_m.get(p).hash
                   for p in source_m.paths())

    @staticmethod
    def _prune_empty_dirs(root: Path):
        for dirpath, _dirnames, _filenames in os.walk(root, topdown=False):
            if Path(dirpath) != root and not os.listdir(dirpath):
                os.rmdir(dirpath)


def sync_directories(source, target, delete_orphans=False, dry_run=False,
                     ignore=None, chunk_size=65536) -> SyncReport:
    config = SyncConfig(source=str(source), target=str(target),
                        delete_orphans=delete_orphans, dry_run=dry_run,
                        ignore=list(ignore or []), chunk_size=chunk_size)
    return SyncEngine(config).sync()
