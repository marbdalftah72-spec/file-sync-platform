# Usage

Set `PYTHONPATH=src` (or `pip install -e .`).

## CLI

```bash
python -m filesync.cli scan ./source --out manifest.json
python -m filesync.cli scan ./source --ignore '*.log' --ignore 'build'
python -m filesync.cli diff ./source ./target          # exit 1 if different
python -m filesync.cli sync ./source ./target --dry-run
python -m filesync.cli sync ./source ./target --delete --json
python -m filesync.cli sync ./source ./target --markdown
python -m filesync.cli verify ./source ./target        # exit 0 iff identical
python -m filesync.cli dedup ./source
python -m filesync.cli init-config sync.json --source ./source --target ./target --delete
python -m filesync.cli health
python -m filesync --version
```

Exit codes: `0` success/identical, `1` differences or sync errors,
`2` usage/IO/validation errors.

## Config file

```json
{
  "source": "./source",
  "target": "./target",
  "chunk_size": 65536,
  "ignore": ["*.log"],
  "delete_orphans": true,
  "dry_run": false,
  "compress": false,
  "verify": true
}
```

Load it with `SyncConfig.load("sync.json")` and run
`SyncEngine(config).sync()`.

## Snapshots & rollback planning

```python
from filesync.manifest import build_manifest
from filesync.versioning import SnapshotManager

snaps = SnapshotManager("snapshots/")
snap = snaps.create(build_manifest("source"), label="before-release")
# later:
plan = snaps.restore_plan(snap.id, build_manifest("source"))
print(plan["added_paths"], plan["modified_paths"], plan["deleted_paths"])
```

## Conflicts (three-way)

```python
from filesync.api import FileSyncAPI
api = FileSyncAPI()
print(api.conflicts("base/", "local/", "remote/", strategy="keep-both"))
```
