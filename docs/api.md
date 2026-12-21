# API reference

## `filesync` package

- `sync_directories(source, target, delete_orphans=False, dry_run=False, ignore=None, chunk_size=65536) -> SyncReport`
- `build_manifest(root, ignore=None, chunk_size=65536) -> Manifest`
- `diff_manifests(source, target) -> DiffResult`
- `plan_sync(source, target, delete_orphans=False) -> SyncPlan`
- `SyncConfig(source, target, ...)` — `.validate()`, `.save(path)`, `SyncConfig.load(path)`
- `SyncEngine(config, event_log=None, database=None)` — `.plan()`, `.diff()`, `.verify()`, `.sync()`

## `FileSyncAPI` (all returns are plain dicts)

| Method | Returns |
|---|---|
| `health()` | `{status, version, jobs}` |
| `stats()` | job/event/database totals |
| `create_job(name, source, target, delete_orphans=False, ignore=None)` | job dict with `id` |
| `list_jobs()` / `get_job(id)` / `delete_job(id)` | job dict(s) |
| `run_job(id, dry_run=False)` | report dict incl. `counts`, `ok`, `verified` |
| `get_report(id)` | last report for the job |
| `scan(root)` | manifest summary |
| `diff(source, target)` / `verify(source, target)` | diff dict / `{identical}` |
| `dedup_stats(root)` | chunk dedup statistics |
| `conflicts(base, local, remote, strategy="keep-newer")` | conflicts + resolutions |
| `history(limit=20)` | persisted run rows (SQLite) |

Errors: unknown job/report/snapshot raise `KeyError`; invalid input
raises `filesync.validation.ValidationError` (a `ValueError`).

## Subsystem highlights

- `filesync.chunking.split_bytes(data, size)` / `reassemble(chunks)` /
  `changed_chunks(old_refs, new_refs)`
- `filesync.storage.LocalVault(root)` — `.put(data) -> hash`, `.get(hash)`,
  `.has`, `.delete`, `.stats`
- `filesync.versioning.SnapshotManager(root)` — `.create(manifest, label)`,
  `.list()`, `.restore_plan(id, current)`, `.prune(keep)`
- `filesync.persistence.SyncDatabase(path)` — `.record_run(report)`,
  `.list_runs()`, `.totals()`
- `filesync.scheduler.parse_interval("15m")`, `IntervalSchedule`
- `filesync.reporting.SyncReport` — `.to_dict()`, `.to_text()`, `.to_markdown()`
