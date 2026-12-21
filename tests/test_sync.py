import tempfile
import unittest
from pathlib import Path

import helpers
from filesync.conflicts import (conflict_copy_name, detect_conflicts,
                                resolve_all, resolve_conflict)
from filesync.diff import diff_manifests, plan_sync
from filesync.engine import SyncEngine, sync_directories
from filesync.config import SyncConfig
from filesync.manifest import Manifest, build_manifest
from filesync.models import Conflict
from filesync.scanner import extension_stats, scan_directory


class TreeCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.src = helpers.write_tree(self.root / "src", {
            "a.txt": "alpha", "sub/b.md": "# bee", "sub/deep/c.bin": b"\x00\x01" * 100})
        self.dst = self.root / "dst"

    def tearDown(self):
        self._tmp.cleanup()


class TestScannerManifest(TreeCase):
    def test_scan_finds_all_sorted(self):
        entries = scan_directory(self.src)
        self.assertEqual([e.path for e in entries],
                         ["a.txt", "sub/b.md", "sub/deep/c.bin"])
        self.assertEqual(entries[0].extension, "txt")
        self.assertTrue(entries[0].chunks)

    def test_scan_missing_raises(self):
        with self.assertRaises(FileNotFoundError):
            scan_directory(self.root / "nope")

    def test_scan_ignores(self):
        helpers.write_tree(self.src, {"debug.log": "x", "keep.txt": "y"})
        paths = [e.path for e in scan_directory(self.src, ignore=["*.log"])]
        self.assertNotIn("debug.log", paths)
        self.assertIn("keep.txt", paths)

    def test_extension_stats(self):
        stats = extension_stats(scan_directory(self.src))
        self.assertEqual(stats["txt"]["count"], 1)
        self.assertEqual(stats["bin"]["bytes"], 200)

    def test_manifest_round_trip(self):
        m = build_manifest(self.src)
        path = self.root / "m.json"
        m.save(path)
        loaded = Manifest.load(path)
        self.assertEqual(loaded.paths(), m.paths())
        self.assertEqual(loaded.total_bytes, m.total_bytes)
        self.assertEqual(len(loaded), 3)
        self.assertIn("a.txt", loaded)

    def test_manifest_from_dict_validates(self):
        with self.assertRaises(ValueError):
            Manifest.from_dict({"entries": [{"path": "../x", "size": 1, "hash": "a" * 64}]})


class TestDiffPlan(TreeCase):
    def test_diff_classification(self):
        helpers.write_tree(self.dst, {"a.txt": "alpha", "sub/b.md": "CHANGED",
                                      "orphan.txt": "old"})
        d = diff_manifests(build_manifest(self.src), build_manifest(self.dst))
        self.assertEqual(d.added, ["sub/deep/c.bin"])
        self.assertEqual(d.modified, ["sub/b.md"])
        self.assertEqual(d.deleted, ["orphan.txt"])
        self.assertEqual(d.unchanged, ["a.txt"])
        self.assertFalse(d.is_identical)
        self.assertEqual(d.counts()["added"], 1)

    def test_identical(self):
        d = diff_manifests(build_manifest(self.src), build_manifest(self.src))
        self.assertTrue(d.is_identical)

    def test_plan_delete_opt_in(self):
        helpers.write_tree(self.dst, {"orphan.txt": "old"})
        src_m, dst_m = build_manifest(self.src), build_manifest(self.dst)
        self.assertEqual(plan_sync(src_m, dst_m).delete, [])
        plan = plan_sync(src_m, dst_m, delete_orphans=True)
        self.assertEqual(plan.delete, ["orphan.txt"])
        self.assertGreater(plan.bytes_to_copy, 0)
        self.assertEqual(plan.to_dict()["files_to_copy"], 3)


class TestEngine(TreeCase):
    def test_sync_copies_and_verifies(self):
        report = sync_directories(self.src, self.dst)
        self.assertTrue(report.ok)
        self.assertTrue(report.verified)
        self.assertEqual(report.files_copied, 3)
        self.assertEqual((self.dst / "a.txt").read_text(), "alpha")

    def test_second_sync_is_noop(self):
        sync_directories(self.src, self.dst)
        report = sync_directories(self.src, self.dst)
        self.assertEqual(report.copied, [])
        self.assertEqual(len(report.skipped), 3)

    def test_modified_file_recopied(self):
        sync_directories(self.src, self.dst)
        (self.src / "a.txt").write_text("alpha v2")
        report = sync_directories(self.src, self.dst)
        self.assertEqual(report.copied, ["a.txt"])
        self.assertEqual((self.dst / "a.txt").read_text(), "alpha v2")

    def test_delete_orphans_and_prune_dirs(self):
        helpers.write_tree(self.dst, {"gone/x.txt": "old"})
        report = sync_directories(self.src, self.dst, delete_orphans=True)
        self.assertEqual(report.deleted, ["gone/x.txt"])
        self.assertFalse((self.dst / "gone").exists())
        self.assertTrue(report.verified)

    def test_orphans_kept_by_default(self):
        helpers.write_tree(self.dst, {"orphan.txt": "old"})
        sync_directories(self.src, self.dst)
        self.assertTrue((self.dst / "orphan.txt").exists())

    def test_dry_run_writes_nothing(self):
        report = sync_directories(self.src, self.dst, dry_run=True)
        self.assertEqual(len(report.copied), 3)
        self.assertFalse(self.dst.exists())

    def test_engine_plan_and_verify(self):
        engine = SyncEngine(SyncConfig(source=str(self.src), target=str(self.dst)))
        self.assertEqual(len(engine.plan().copy), 3)
        self.assertFalse(engine.verify())
        engine.sync()
        self.assertTrue(engine.verify())


class TestConflicts(TreeCase):
    def _manifests(self):
        base = helpers.write_tree(self.root / "base", {"f.txt": "base", "g.txt": "g"})
        local = helpers.write_tree(self.root / "local", {"f.txt": "local", "g.txt": "g"})
        remote = helpers.write_tree(self.root / "remote", {"f.txt": "remote", "g.txt": "g2"})
        return build_manifest(base), build_manifest(local), build_manifest(remote)

    def test_detect_both_modified_only(self):
        base, local, remote = self._manifests()
        conflicts = detect_conflicts(base, local, remote)
        self.assertEqual([(c.path, c.kind) for c in conflicts],
                         [("f.txt", "both-modified")])

    def test_no_conflict_when_one_side_changes(self):
        base = helpers.write_tree(self.root / "b2", {"f.txt": "base"})
        local = helpers.write_tree(self.root / "l2", {"f.txt": "new"})
        remote = helpers.write_tree(self.root / "r2", {"f.txt": "base"})
        self.assertEqual(detect_conflicts(build_manifest(base), build_manifest(local),
                                          build_manifest(remote)), [])

    def test_both_added_and_delete_modify(self):
        base = helpers.write_tree(self.root / "b3", {"d.txt": "base"})
        local = helpers.write_tree(self.root / "l3", {"n.txt": "local"})
        remote = helpers.write_tree(self.root / "r3", {"n.txt": "remote", "d.txt": "edited"})
        kinds = {c.path: c.kind for c in detect_conflicts(
            build_manifest(base), build_manifest(local), build_manifest(remote))}
        self.assertEqual(kinds, {"n.txt": "both-added", "d.txt": "delete-modify"})

    def test_strategies(self):
        c = Conflict(path="dir/f.txt", kind="both-modified",
                     local_mtime=10, remote_mtime=20)
        self.assertEqual(resolve_conflict(c, "keep-local")["winner"], "local")
        self.assertEqual(resolve_conflict(c, "keep-remote")["winner"], "remote")
        self.assertEqual(resolve_conflict(c, "keep-newer")["winner"], "remote")
        both = resolve_conflict(c, "keep-both")
        self.assertEqual(both["extra_copy"], "dir/f.conflict.txt")
        with self.assertRaises(ValueError):
            resolve_conflict(c, "coin-flip")

    def test_copy_name_and_resolve_all(self):
        self.assertEqual(conflict_copy_name("README"), "README.conflict")
        out = resolve_all([Conflict(path="a.txt", kind="both-added")], "keep-local")
        self.assertEqual(len(out), 1)


if __name__ == "__main__":
    unittest.main()
