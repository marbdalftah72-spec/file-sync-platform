"""Named manifest snapshots and restore planning."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from .diff import diff_manifests
from .manifest import Manifest
from .models import Snapshot


class SnapshotManager:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._index_path = self.root / "index.json"
        self._snapshots = self._load_index()

    def _load_index(self):
        if self._index_path.is_file():
            data = json.loads(self._index_path.read_text(encoding="utf-8"))
            return [Snapshot.from_dict(d) for d in data]
        return []

    def _save_index(self):
        self._index_path.write_text(
            json.dumps([s.to_dict() for s in self._snapshots], indent=2),
            encoding="utf-8")

    def create(self, manifest: Manifest, label: str = "") -> Snapshot:
        created = time.time()
        seed = f"{label}:{created}:{manifest.total_bytes}:{len(manifest)}"
        snap_id = hashlib.sha256(seed.encode()).hexdigest()[:16]
        manifest_path = self.root / f"{snap_id}.json"
        manifest.save(manifest_path)
        snap = Snapshot(id=snap_id, label=label or snap_id, created_at=created,
                        file_count=len(manifest), total_bytes=manifest.total_bytes,
                        manifest_path=str(manifest_path))
        self._snapshots.append(snap)
        self._save_index()
        return snap

    def list(self):
        return sorted(self._snapshots, key=lambda s: s.created_at)

    def get(self, snap_id):
        for snap in self._snapshots:
            if snap.id == snap_id or snap.label == snap_id:
                return snap
        raise KeyError(f"snapshot not found: {snap_id}")

    def load_manifest(self, snap_id) -> Manifest:
        return Manifest.load(self.get(snap_id).manifest_path)

    def restore_plan(self, snap_id, current: Manifest) -> dict:
        """Changes needed to return ``current`` tree to the snapshot state."""
        target_state = self.load_manifest(snap_id)
        diff = diff_manifests(target_state, current)
        return {"snapshot": snap_id, **diff.to_dict()}

    def delete(self, snap_id) -> bool:
        snap = self.get(snap_id)
        Path(snap.manifest_path).unlink(missing_ok=True)
        self._snapshots = [s for s in self._snapshots if s.id != snap.id]
        self._save_index()
        return True

    def prune(self, keep: int) -> int:
        """Keep only the newest ``keep`` snapshots; return removed count."""
        if keep < 0:
            raise ValueError("keep must be >= 0")
        ordered = self.list()
        excess = ordered[:-keep] if keep else ordered
        for snap in excess:
            self.delete(snap.id)
        return len(excess)
