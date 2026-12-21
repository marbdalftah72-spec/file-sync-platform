import tempfile
import unittest
from pathlib import Path

import helpers
from filesync.config import SyncConfig
from filesync.dedup import DedupIndex
from filesync.engine import sync_directories
from filesync.events import EventLog
from filesync.hashing import sha256_bytes
from filesync.manifest import build_manifest
from filesync.persistence import SyncDatabase
from filesync.storage import LocalVault
from filesync.validation import ValidationError
from filesync.versioning import SnapshotManager


class TestVault(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.vault = LocalVault(Path(self._tmp.name) / "vault")

    def tearDown(self):
        self._tmp.cleanup()

    def test_put_get_has(self):
        h = self.vault.put(b"payload")
        self.assertEqual(h, sha256_bytes(b"payload"))
        self.assertTrue(self.vault.has(h))
        self.assertEqual(self.vault.get(h), b"payload")

    def test_put_is_idempotent(self):
        h1 = self.vault.put(b"same"); h2 = self.vault.put(b"same")
        self.assertEqual(h1, h2)
        self.assertEqual(self.vault.stats()["blob_count"], 1)

    def test_put_verified_rejects_mismatch(self):
        with self.assertRaises(ValidationError):
            self.vault.put_verified(b"data", "0" * 64)

    def test_get_missing_and_delete(self):
        with self.assertRaises(KeyError):
            self.vault.get("a" * 64)
        h = self.vault.put(b"bye")
        self.assertTrue(self.vault.delete(h))
        self.assertFalse(self.vault.delete(h))
        self.assertEqual(self.vault.list_blobs(), [])

    def test_invalid_hash_rejected(self):
        with self.assertRaises(ValidationError):
            self.vault.get("../../etc")


class TestDedupAndSnapshots(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.src = helpers.write_tree(self.root / "src", {
            "one.bin": b"A" * 1000, "two.bin": b"A" * 1000, "three.txt": "unique"})

    def tearDown(self):
        self._tmp.cleanup()

    def test_dedup_savings(self):
        index = DedupIndex()
        index.add_manifest(build_manifest(self.src, chunk_size=1000))
        stats = index.stats()
        self.assertGreater(stats["duplicate_chunks"], 0)
        self.assertGreater(stats["saved_bytes"], 0)
        self.assertLess(stats["dedup_ratio"], 1.0)

    def test_dedup_add_chunk_return(self):
        index = DedupIndex()
        self.assertTrue(index.add_chunk("a" * 64, 10))
        self.assertFalse(index.add_chunk("a" * 64, 10))
        self.assertTrue(index.has("a" * 64))

    def test_snapshot_lifecycle(self):
        mgr = SnapshotManager(self.root / "snaps")
        snap = mgr.create(build_manifest(self.src), label="v1")
        self.assertEqual(snap.file_count, 3)
        self.assertEqual([s.label for s in mgr.list()], ["v1"])
        self.assertEqual(mgr.get("v1").id, snap.id)
        self.assertEqual(mgr.load_manifest(snap.id).paths(),
                         ["one.bin", "three.txt", "two.bin"])

    def test_restore_plan(self):
        mgr = SnapshotManager(self.root / "snaps")
        snap = mgr.create(build_manifest(self.src), label="v1")
        (self.src / "three.txt").write_text("changed")
        (self.src / "extra.txt").write_text("new")
        plan = mgr.restore_plan(snap.id, build_manifest(self.src))
        self.assertEqual(plan["modified_paths"], ["three.txt"])
        self.assertEqual(plan["deleted_paths"], ["extra.txt"])

    def test_snapshot_prune_and_delete(self):
        mgr = SnapshotManager(self.root / "snaps")
        for i in range(3):
            mgr.create(build_manifest(self.src), label=f"s{i}")
        self.assertEqual(mgr.prune(keep=1), 2)
        self.assertEqual(len(mgr.list()), 1)
        self.assertTrue(mgr.delete(mgr.list()[0].id))
        with self.assertRaises(KeyError):
            mgr.get("missing")

    def test_snapshot_index_persists(self):
        mgr = SnapshotManager(self.root / "snaps")
        mgr.create(build_manifest(self.src), label="kept")
        reopened = SnapshotManager(self.root / "snaps")
        self.assertEqual([s.label for s in reopened.list()], ["kept"])


class TestPersistenceEventsConfig(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.src = helpers.write_tree(self.root / "src", {"a.txt": "alpha"})
        self.dst = self.root / "dst"

    def tearDown(self):
        self._tmp.cleanup()

    def test_database_records_runs(self):
        db = SyncDatabase(":memory:")
        report = sync_directories(self.src, self.dst)
        run_id = db.record_run(report)
        db.record_file(run_id, "a.txt", "copy", 5, "a" * 64)
        self.assertEqual(db.get_run(run_id)["copied"], 1)
        self.assertEqual(len(db.list_runs()), 1)
        self.assertEqual(db.file_records(run_id)[0]["action"], "copy")
        self.assertEqual(db.totals()["runs"], 1)
        self.assertIsNone(db.get_run(9999))
        db.close()

    def test_database_file_backed(self):
        path = self.root / "history.db"
        db = SyncDatabase(str(path))
        db.record_run(sync_directories(self.src, self.dst))
        db.close()
        self.assertTrue(path.is_file())
        self.assertEqual(SyncDatabase(str(path)).totals()["runs"], 1)

    def test_event_log_memory(self):
        log = EventLog()
        log.record("sync.started", "go", files=3)
        log.record("sync.finished", "done")
        self.assertEqual(len(log), 2)
        self.assertEqual(len(log.filter(kind="sync.started")), 1)
        self.assertEqual(log.kinds(), {"sync.started": 1, "sync.finished": 1})

    def test_event_log_jsonl_persists(self):
        path = self.root / "events.jsonl"
        EventLog(path).record("job.created", "nightly")
        reopened = EventLog(path)
        self.assertEqual(len(reopened), 1)
        self.assertEqual(reopened.all()[0]["message"], "nightly")

    def test_config_round_trip(self):
        cfg = SyncConfig(source="a", target="b", delete_orphans=True, ignore=["*.log"])
        path = self.root / "sync.json"
        cfg.save(path)
        loaded = SyncConfig.load(path)
        self.assertEqual(loaded.to_dict(), cfg.to_dict())

    def test_config_rejects_same_source_target(self):
        with self.assertRaises(ValidationError):
            SyncConfig(source="a", target="a").validate()
        with self.assertRaises(ValidationError):
            SyncConfig.from_dict({"source": "a"})


if __name__ == "__main__":
    unittest.main()
