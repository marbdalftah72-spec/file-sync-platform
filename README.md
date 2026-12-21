# File Sync Platform

A runnable, Python-standard-library-only file synchronization platform.
It scans directories, builds content-addressed manifests, chunks and hashes
files, deduplicates identical chunks, detects changes and conflicts, syncs
trees (with optional orphan deletion and dry-run), compresses payloads,
records snapshots for rollback planning, persists run history in SQLite,
emits audit events, validates inputs, and produces human- and
machine-readable reports.

No third-party dependencies. Python 3.10+.

## Features

- **Scanner** — recursive directory walk with ignore rules (glob patterns).
- **Hashing & chunking** — SHA-256 file hashes, fixed-size content chunks.
- **Manifests** — JSON manifests of a tree: path, size, mtime, hash, chunks.
- **Diff & planning** — added / modified / deleted / unchanged classification.
- **Sync engine** — copy changed files, optionally delete orphans, dry-run,
  post-sync verification, byte/file accounting.
- **Conflicts** — three-way (base/local/remote) conflict detection and
  resolution strategies: keep-local, keep-remote, keep-newer, keep-both.
- **Deduplication** — chunk-level dedup index with savings statistics.
- **Compression** — zlib payload compression with ratio reporting.
- **Versioning** — named snapshots of manifests, listing and restore plans.
- **Persistence** — SQLite run history and per-file records.
- **Events / audit** — append-only JSONL event log with filtering.
- **Scheduler** — interval scheduling helpers (next run, due checks).
- **Validation** — path safety (no traversal), config and manifest checks.
- **Reporting** — text, Markdown, and dict/JSON sync reports.
- **Interfaces** — a full CLI and an in-process API-like facade
  (`FileSyncAPI`) suitable for embedding or wrapping in a web service.

## Quick start

```bash
cd project91-file-sync-platform
export PYTHONPATH=src

# scan a directory into a manifest
python -m filesync.cli scan ./source --out manifest.json

# preview what would change
python -m filesync.cli diff ./source ./target

# sync (add --delete to remove orphans, --dry-run to preview)
python -m filesync.cli sync ./source ./target --delete

# verify two trees are identical
python -m filesync.cli verify ./source ./target

# write a starter config
python -m filesync.cli init-config sync.json --source ./source --target ./target
```

## Python API

```python
from filesync import FileSyncAPI, sync_directories

report = sync_directories("source", "target", delete_orphans=True)
print(report.to_text())

api = FileSyncAPI()
job = api.create_job("nightly", "source", "target", delete_orphans=True)
result = api.run_job(job["id"])
print(api.health(), api.stats())
```

## Project layout

```
src/filesync/     21 modules: models, hashing, chunking, filters, scanner,
                  manifest, diff, conflicts, storage, compression, dedup,
                  versioning, persistence, events, config, validation,
                  reporting, scheduler, engine, api, cli
tests/            unittest suite (50+ tests)
docs/             architecture, usage, API reference
examples/         runnable demo
```

## Running tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).


---

## 🖼️ Project Snapshot

![File Sync Platform cover](https://capsule-render.vercel.app/api?type=waving&color=0:0f2027,50:203a43,100:2c5364&height=160&section=header&text=File%20Sync%20Platform&fontSize=38&fontColor=ffffff&animation=fadeIn)

![File Sync Platform repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=file-sync-platform&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [💼 LinkedIn](https://www.linkedin.com/in/ammar-abdelfttah-4279b0325/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)
