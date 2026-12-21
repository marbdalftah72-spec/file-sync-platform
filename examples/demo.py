"""Runnable demo: create a tree, sync it, change it, sync again."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filesync import FileSyncAPI, sync_directories  # noqa: E402


def main():
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "source", Path(tmp) / "target"
        (src / "docs").mkdir(parents=True)
        (src / "hello.txt").write_text("hello sync\n")
        (src / "docs" / "notes.md").write_text("# notes\n" * 50)
        (src / "data.bin").write_bytes(bytes(range(256)) * 40)

        print(sync_directories(src, dst, delete_orphans=True).to_text())

        (src / "hello.txt").write_text("hello again\n")
        (dst / "stale.txt").write_text("orphan\n")

        api = FileSyncAPI()
        job = api.create_job("demo", src, dst, delete_orphans=True)
        result = api.run_job(job["id"])
        print("second run:", result["counts"], "verified:", result["verified"])
        print("identical now:", api.verify(src, dst))
        print("dedup:", api.dedup_stats(src))
        print("health:", api.health())


if __name__ == "__main__":
    main()
