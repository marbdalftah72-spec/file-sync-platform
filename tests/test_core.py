import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401
from filesync import chunking, compression, hashing, scheduler
from filesync.filters import IgnoreRules
from filesync.reporting import SyncReport, human_bytes
from filesync.validation import (ValidationError, ensure_relative, safe_join,
                                 validate_config_dict, validate_manifest_dict)


class TestHashing(unittest.TestCase):
    def test_bytes_known_vector(self):
        self.assertEqual(hashing.sha256_bytes(b"abc"),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_text_matches_bytes(self):
        self.assertEqual(hashing.sha256_text("abc"), hashing.sha256_bytes(b"abc"))

    def test_file_and_verify(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "f.txt"; p.write_text("data")
            h = hashing.sha256_file(p)
            self.assertTrue(hashing.verify_file(p, h))
            self.assertFalse(hashing.verify_file(p, "0" * 64))
            self.assertFalse(hashing.verify_file(Path(d) / "nope", h))

    def test_verify_bytes_and_valid(self):
        h = hashing.sha256_bytes(b"x")
        self.assertTrue(hashing.verify_bytes(b"x", h))
        self.assertTrue(hashing.is_valid_hash(h))
        self.assertFalse(hashing.is_valid_hash("xyz"))
        self.assertFalse(hashing.is_valid_hash(None))

    def test_short_hash(self):
        self.assertEqual(hashing.short_hash("abcdef", 3), "abc")
        with self.assertRaises(ValueError):
            hashing.short_hash("abc", 0)


class TestChunking(unittest.TestCase):
    def test_split_and_reassemble(self):
        data = bytes(range(256)) * 3
        chunks = chunking.split_bytes(data, 100)
        self.assertEqual(len(chunks), 8)
        self.assertEqual(chunking.reassemble(list(reversed(chunks))), data)

    def test_empty(self):
        self.assertEqual(chunking.split_bytes(b"", 10), [])
        self.assertEqual(chunking.expected_chunk_count(0, 10), 0)

    def test_bad_size(self):
        with self.assertRaises(ValueError):
            chunking.split_bytes(b"x", 0)

    def test_expected_count(self):
        self.assertEqual(chunking.expected_chunk_count(101, 100), 2)
        self.assertEqual(chunking.expected_chunk_count(100, 100), 1)

    def test_changed_chunks(self):
        old = chunking.chunk_refs(b"a" * 20, 10)
        new = chunking.chunk_refs(b"a" * 10 + b"b" * 10, 10)
        self.assertEqual(chunking.changed_chunks(old, new), [1])

    def test_chunk_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "f.bin"; p.write_bytes(b"z" * 250)
            chunks = chunking.chunk_file(p, 100)
            self.assertEqual([c.size for c in chunks], [100, 100, 50])
            self.assertEqual(chunks[0].ref().index, 0)


class TestFilters(unittest.TestCase):
    def test_defaults(self):
        r = IgnoreRules()
        self.assertTrue(r.should_ignore("__pycache__/x.pyc"))
        self.assertTrue(r.should_ignore("a/b.tmp"))
        self.assertFalse(r.should_ignore("a/b.txt"))

    def test_custom_glob(self):
        r = IgnoreRules(["*.log", "build"], use_defaults=False)
        self.assertTrue(r.should_ignore("x/y.log"))
        self.assertTrue(r.should_ignore("build/out.bin"))
        self.assertFalse(r.should_ignore("src/main.py"))

    def test_filter_paths_and_from_lines(self):
        r = IgnoreRules.from_lines("# comment\n*.log\n\n", use_defaults=False)
        self.assertEqual(r.filter_paths(["a.txt", "b.log"]), ["a.txt"])

    def test_add_dedupes(self):
        r = IgnoreRules(use_defaults=False)
        r.add("*.log").add("*.log")
        self.assertEqual(r.to_list(), ["*.log"])


class TestValidation(unittest.TestCase):
    def test_ensure_relative_ok(self):
        self.assertEqual(ensure_relative("a/./b.txt"), "a/b.txt")

    def test_traversal_rejected(self):
        for bad in ("../etc/passwd", "/abs/path", "", "a/../../b"):
            with self.assertRaises(ValidationError):
                ensure_relative(bad)

    def test_safe_join(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(safe_join(d, "a/b.txt"), Path(d).resolve() / "a/b.txt")
            with self.assertRaises(ValidationError):
                safe_join(d, "../escape")

    def test_config_errors(self):
        self.assertEqual(validate_config_dict({"source": "a", "target": "b"}), [])
        errors = validate_config_dict({"source": "a", "target": "a", "chunk_size": -1})
        self.assertEqual(len(errors), 2)
        self.assertTrue(validate_config_dict("nope"))

    def test_manifest_errors(self):
        good = {"entries": [{"path": "a.txt", "size": 1, "hash": "a" * 64}]}
        self.assertEqual(validate_manifest_dict(good), [])
        bad = {"entries": [{"path": "../x", "size": -1, "hash": "zz"},
                           {"path": "a.txt", "size": 1, "hash": "a" * 64},
                           {"path": "a.txt", "size": 1, "hash": "a" * 64}]}
        self.assertGreaterEqual(len(validate_manifest_dict(bad)), 3)


class TestCompressionSchedulerReporting(unittest.TestCase):
    def test_round_trip(self):
        data = b"hello " * 500
        self.assertEqual(compression.decompress_bytes(compression.compress_bytes(data)), data)

    def test_ratio_and_maybe(self):
        self.assertLess(compression.compression_ratio(b"a" * 10000), 0.1)
        self.assertEqual(compression.compression_ratio(b""), 1.0)
        payload, packed = compression.maybe_compress(b"a" * 10000)
        self.assertTrue(packed)
        payload, packed = compression.maybe_compress(bytes(range(256)))
        self.assertFalse(packed)

    def test_savings_report(self):
        r = compression.savings_report([b"a" * 1000, b"b" * 1000])
        self.assertEqual(r["original_bytes"], 2000)
        self.assertGreater(r["saved_bytes"], 0)

    def test_parse_interval(self):
        self.assertEqual(scheduler.parse_interval("30s"), 30)
        self.assertEqual(scheduler.parse_interval("15m"), 900)
        self.assertEqual(scheduler.parse_interval("2h"), 7200)
        self.assertEqual(scheduler.parse_interval("1d"), 86400)
        self.assertEqual(scheduler.parse_interval(45), 45.0)
        with self.assertRaises(ValueError):
            scheduler.parse_interval("0s")

    def test_schedule_due_math(self):
        s = scheduler.IntervalSchedule(100, last_run=1000)
        self.assertEqual(s.next_run(), 1100)
        self.assertFalse(s.is_due(1050))
        self.assertTrue(s.is_due(1100))
        self.assertEqual(s.seconds_until_due(1050), 50)
        self.assertEqual(s.runs_between(1000, 1350), 3)
        s.mark_run(2000)
        self.assertEqual(s.next_run(), 2100)

    def test_human_bytes(self):
        self.assertEqual(human_bytes(512), "512 B")
        self.assertEqual(human_bytes(2048), "2.0 KiB")
        self.assertEqual(human_bytes(5 * 1024 * 1024), "5.0 MiB")

    def test_report_renderings(self):
        r = SyncReport(source="a", target="b", copied=["x"], bytes_copied=10)
        self.assertTrue(r.ok)
        self.assertEqual(r.counts()["copied"], 1)
        self.assertIn("copied:", r.to_text())
        self.assertIn("| copied | 1 |", r.to_markdown())
        self.assertEqual(r.to_dict()["bytes_copied"], 10)


if __name__ == "__main__":
    unittest.main()
