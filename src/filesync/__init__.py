"""File Sync Platform — stdlib-only directory synchronization."""

__version__ = "1.0.0"

from .api import FileSyncAPI
from .config import SyncConfig
from .engine import SyncEngine, sync_directories
from .manifest import Manifest, build_manifest
from .diff import diff_manifests, plan_sync
from .reporting import SyncReport

__all__ = [
    "__version__", "FileSyncAPI", "SyncConfig", "SyncEngine",
    "sync_directories", "Manifest", "build_manifest",
    "diff_manifests", "plan_sync", "SyncReport",
]
