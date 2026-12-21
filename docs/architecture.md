# Architecture

## Pipeline

```
scan ──> manifest ──> diff ──> plan ──> engine (copy/delete) ──> verify
            │            │                    │                      │
        chunking     conflicts            events/audit           reporting
        hashing      dedup                persistence (SQLite)
        filters                           snapshots (versioning)
```

1. **Scanner** walks a tree (honoring ignore rules) and produces
   `FileEntry` records: relative POSIX path, size, mtime, SHA-256 hash,
   and fixed-size chunk references.
2. **Manifest** is the JSON-serializable snapshot of a tree.
3. **Diff** classifies paths as added / modified / deleted / unchanged
   by comparing hashes — never mtimes alone.
4. **Plan** turns a diff into copy/delete/skip lists with byte totals;
   orphan deletion is opt-in.
5. **Engine** executes the plan with path-safety checks (`safe_join`
   rejects traversal), records audit events, optionally persists the run
   to SQLite, and verifies the result by re-scanning the target.
6. **Report** renders the outcome as dict/JSON, text, or Markdown.

## Subsystems

| Module | Responsibility |
|---|---|
| `models` | `FileEntry`, `ChunkRef`, `Conflict`, `Snapshot`, `SyncJob` |
| `hashing` | SHA-256 for bytes/text/files, verification |
| `chunking` | fixed-size splitting, reassembly, changed-chunk detection |
| `filters` | glob ignore rules with sensible defaults |
| `scanner` | recursive walk → entries; extension statistics |
| `manifest` | tree manifest, JSON save/load, validation on load |
| `diff` | manifest diff + sync planning |
| `conflicts` | three-way detection; keep-local/remote/newer/both |
| `storage` | content-addressed blob vault (hash fan-out dirs) |
| `compression` | zlib payloads, ratios, thresholded compression |
| `dedup` | chunk dedup index and savings statistics |
| `versioning` | named snapshots, restore plans, pruning |
| `persistence` | SQLite run history + per-file records |
| `events` | append-only audit log (memory + JSONL) |
| `config` | typed config with validation and JSON I/O |
| `validation` | path safety, config/manifest schema checks |
| `reporting` | `SyncReport`, human byte sizes, text/Markdown |
| `scheduler` | interval parsing and due-time math |
| `engine` | orchestrates plan → execute → verify |
| `api` | `FileSyncAPI` job facade returning plain dicts |
| `cli` | argparse CLI over the same core |

## Design decisions

- **Hash-based change detection** avoids clock-skew false positives.
- **Dry-run is a first-class mode**: the plan is computed and reported,
  nothing is written (the target directory is not even created).
- **Deletion is opt-in** (`delete_orphans`) because it is destructive;
  empty directories left behind are pruned only in that mode.
- **Verification re-scans** rather than trusting copy return values.
- **Stdlib only**: `hashlib`, `sqlite3`, `zlib`, `argparse`, `fnmatch`,
  `shutil`, `json`, `dataclasses`.
