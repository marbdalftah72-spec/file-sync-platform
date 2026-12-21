"""API-like in-process facade (embeddable; wrap with HTTP if desired)."""
from __future__ import annotations

import itertools

from . import __version__
from .config import SyncConfig
from .conflicts import detect_conflicts, resolve_all
from .dedup import DedupIndex
from .diff import diff_manifests
from .engine import SyncEngine
from .events import EventLog
from .manifest import build_manifest
from .models import SyncJob
from .persistence import SyncDatabase
from .validation import ValidationError


class FileSyncAPI:
    """Job registry + operations. Every method returns plain dicts."""

    def __init__(self, database_path=":memory:"):
        self._jobs = {}
        self._ids = itertools.count(1)
        self.events = EventLog()
        self.database = SyncDatabase(database_path)
        self._reports = {}

    # -- meta ----------------------------------------------------------
    def health(self):
        return {"status": "ok", "version": __version__, "jobs": len(self._jobs)}

    def stats(self):
        return {"jobs": len(self._jobs), "events": len(self.events),
                "event_kinds": self.events.kinds(), "database": self.database.totals()}

    # -- jobs ----------------------------------------------------------
    def create_job(self, name, source, target, delete_orphans=False, ignore=None):
        if not name:
            raise ValidationError("job name is required")
        SyncConfig(source=str(source), target=str(target)).validate()
        job = SyncJob(id=f"job-{next(self._ids)}", name=name, source=str(source),
                      target=str(target), delete_orphans=delete_orphans)
        job._ignore = list(ignore or [])  # runtime-only extra
        self._jobs[job.id] = job
        self.events.record("job.created", name, job_id=job.id)
        return job.to_dict()

    def list_jobs(self):
        return [j.to_dict() for j in self._jobs.values()]

    def get_job(self, job_id):
        job = self._jobs.get(job_id)
        if job is None:
            raise KeyError(f"job not found: {job_id}")
        return job.to_dict()

    def delete_job(self, job_id):
        if self._jobs.pop(job_id, None) is None:
            raise KeyError(f"job not found: {job_id}")
        self.events.record("job.deleted", job_id)
        return {"deleted": job_id}

    def run_job(self, job_id, dry_run=False):
        job = self._jobs.get(job_id)
        if job is None:
            raise KeyError(f"job not found: {job_id}")
        config = SyncConfig(source=job.source, target=job.target,
                            delete_orphans=job.delete_orphans, dry_run=dry_run,
                            ignore=getattr(job, "_ignore", []))
        report = SyncEngine(config, event_log=self.events,
                            database=self.database).sync()
        job.run_count += 1
        job.last_status = "ok" if report.ok else "error"
        result = {"job_id": job_id, **report.to_dict()}
        self._reports[job_id] = result
        return result

    def get_report(self, job_id):
        if job_id not in self._reports:
            raise KeyError(f"no report for job: {job_id}")
        return self._reports[job_id]

    # -- stateless operations ------------------------------------------
    def scan(self, root, ignore=None):
        return build_manifest(root, ignore=ignore).summary()

    def diff(self, source, target):
        return diff_manifests(build_manifest(source), build_manifest(target)).to_dict()

    def verify(self, source, target):
        return {"identical": self.diff(source, target)["identical"]}

    def dedup_stats(self, root):
        index = DedupIndex()
        index.add_manifest(build_manifest(root))
        return index.stats()

    def conflicts(self, base, local, remote, strategy="keep-newer"):
        found = detect_conflicts(build_manifest(base), build_manifest(local),
                                 build_manifest(remote))
        return {"conflicts": [c.to_dict() for c in found],
                "resolutions": resolve_all(found, strategy)}

    def history(self, limit=20):
        return self.database.list_runs(limit)
