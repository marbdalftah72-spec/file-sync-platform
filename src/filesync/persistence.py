"""SQLite persistence for sync-run history."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path


class SyncDatabase:
    def __init__(self, path=":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT, target TEXT, started_at REAL,
                copied INTEGER, deleted INTEGER, skipped INTEGER,
                bytes_copied INTEGER, dry_run INTEGER, ok INTEGER,
                report_json TEXT
            );
            CREATE TABLE IF NOT EXISTS file_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER, path TEXT, action TEXT, size INTEGER, hash TEXT
            );
            """
        )
        self._conn.commit()

    def record_run(self, report) -> int:
        d = report.to_dict() if hasattr(report, "to_dict") else dict(report)
        counts = d.get("counts", {})
        cur = self._conn.execute(
            "INSERT INTO runs (source,target,started_at,copied,deleted,skipped,"
            "bytes_copied,dry_run,ok,report_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (d.get("source", ""), d.get("target", ""), time.time(),
             counts.get("copied", 0), counts.get("deleted", 0),
             counts.get("skipped", 0), d.get("bytes_copied", 0),
             1 if d.get("dry_run") else 0, 1 if d.get("ok", True) else 0,
             json.dumps(d)))
        self._conn.commit()
        return cur.lastrowid

    def record_file(self, run_id, path, action, size=0, hash=""):
        self._conn.execute(
            "INSERT INTO file_records (run_id,path,action,size,hash) VALUES (?,?,?,?,?)",
            (run_id, path, action, size, hash))
        self._conn.commit()

    def list_runs(self, limit=20):
        rows = self._conn.execute(
            "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_run(self, run_id):
        row = self._conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        return dict(row) if row else None

    def file_records(self, run_id):
        rows = self._conn.execute(
            "SELECT * FROM file_records WHERE run_id=? ORDER BY id", (run_id,)).fetchall()
        return [dict(r) for r in rows]

    def totals(self):
        row = self._conn.execute(
            "SELECT COUNT(*) runs, COALESCE(SUM(copied),0) copied,"
            " COALESCE(SUM(bytes_copied),0) bytes FROM runs").fetchone()
        return dict(row)

    def close(self):
        self._conn.close()
