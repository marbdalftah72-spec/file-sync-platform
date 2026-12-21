import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import helpers
from filesync import FileSyncAPI, __version__
from filesync.cli import main as cli_main
from filesync.validation import ValidationError


class ApiCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.src = helpers.write_tree(self.root / "src", {"a.txt": "alpha", "b.txt": "beta"})
        self.dst = self.root / "dst"
        self.api = FileSyncAPI()

    def tearDown(self):
        self._tmp.cleanup()


class TestAPI(ApiCase):
    def test_health_and_stats(self):
        health = self.api.health()
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["version"], __version__)
        self.assertIn("database", self.api.stats())

    def test_job_lifecycle(self):
        job = self.api.create_job("nightly", self.src, self.dst, delete_orphans=True)
        self.assertEqual(self.api.get_job(job["id"])["name"], "nightly")
        result = self.api.run_job(job["id"])
        self.assertTrue(result["ok"])
        self.assertEqual(result["counts"]["copied"], 2)
        self.assertEqual(self.api.get_report(job["id"])["job_id"], job["id"])
        self.assertEqual(self.api.list_jobs()[0]["run_count"], 1)
        self.assertEqual(len(self.api.history()), 1)
        self.assertEqual(self.api.delete_job(job["id"]), {"deleted": job["id"]})

    def test_job_errors(self):
        with self.assertRaises(KeyError):
            self.api.get_job("job-99")
        with self.assertRaises(KeyError):
            self.api.run_job("job-99")
        with self.assertRaises(ValidationError):
            self.api.create_job("", self.src, self.dst)
        with self.assertRaises(ValidationError):
            self.api.create_job("bad", self.src, self.src)

    def test_dry_run_job(self):
        job = self.api.create_job("preview", self.src, self.dst)
        result = self.api.run_job(job["id"], dry_run=True)
        self.assertTrue(result["dry_run"])
        self.assertFalse(self.dst.exists())

    def test_scan_diff_verify(self):
        self.assertEqual(self.api.scan(self.src)["file_count"], 2)
        self.assertFalse(self.api.verify(self.src, self.src)["identical"] is False)
        helpers.write_tree(self.dst, {"a.txt": "alpha"})
        diff = self.api.diff(self.src, self.dst)
        self.assertEqual(diff["added_paths"], ["b.txt"])
        self.assertFalse(self.api.verify(self.src, self.dst)["identical"])

    def test_dedup_and_conflicts_endpoints(self):
        helpers.write_tree(self.src, {"copy.txt": "alpha"})
        stats = self.api.dedup_stats(self.src)
        self.assertIn("dedup_ratio", stats)
        base = helpers.write_tree(self.root / "base", {"f": "1"})
        local = helpers.write_tree(self.root / "local", {"f": "2"})
        remote = helpers.write_tree(self.root / "remote", {"f": "3"})
        out = self.api.conflicts(base, local, remote, strategy="keep-both")
        self.assertEqual(len(out["conflicts"]), 1)
        self.assertEqual(out["resolutions"][0]["action"], "keep-both")


class TestCLI(ApiCase):
    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_main(list(argv))
        return code, out.getvalue()

    def test_scan_and_manifest_out(self):
        manifest = self.root / "m.json"
        code, out = self.run_cli("scan", str(self.src), "--out", str(manifest))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["file_count"], 2)
        self.assertTrue(manifest.is_file())

    def test_sync_then_verify(self):
        code, out = self.run_cli("sync", str(self.src), str(self.dst), "--delete")
        self.assertEqual(code, 0)
        self.assertIn("copied:", out)
        code, out = self.run_cli("verify", str(self.src), str(self.dst))
        self.assertEqual((code, out.strip()), (0, "identical"))

    def test_sync_json_and_markdown(self):
        code, out = self.run_cli("sync", str(self.src), str(self.dst), "--json")
        self.assertEqual(json.loads(out)["counts"]["copied"], 2)
        code, out = self.run_cli("sync", str(self.src), str(self.dst), "--markdown")
        self.assertIn("# Sync report", out)

    def test_diff_exit_codes(self):
        helpers.write_tree(self.dst, {"a.txt": "alpha"})
        code, out = self.run_cli("diff", str(self.src), str(self.dst))
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["added_paths"], ["b.txt"])
        code, _ = self.run_cli("diff", str(self.src), str(self.src))
        self.assertEqual(code, 0)

    def test_dedup_health_init_config(self):
        code, out = self.run_cli("dedup", str(self.src))
        self.assertEqual(code, 0)
        self.assertIn("unique_chunks", json.loads(out))
        code, out = self.run_cli("health")
        self.assertEqual(json.loads(out)["status"], "ok")
        cfg = self.root / "sync.json"
        code, _ = self.run_cli("init-config", str(cfg), "--source", "a",
                               "--target", "b", "--delete")
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(cfg.read_text())["delete_orphans"])

    def test_cli_error_exit_code(self):
        with contextlib.redirect_stderr(io.StringIO()):
            code = cli_main(["scan", str(self.root / "missing")])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
