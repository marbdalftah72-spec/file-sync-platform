"""Command-line interface: filesync <command> ..."""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .api import FileSyncAPI
from .config import SyncConfig
from .dedup import DedupIndex
from .diff import diff_manifests
from .engine import SyncEngine
from .manifest import build_manifest


def build_parser():
    parser = argparse.ArgumentParser(prog="filesync",
                                     description="File Sync Platform CLI")
    parser.add_argument("--version", action="version",
                        version=f"filesync {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("scan", help="scan a directory into a manifest")
    p.add_argument("root")
    p.add_argument("--out", help="write manifest JSON here")
    p.add_argument("--ignore", action="append", default=[])

    p = sub.add_parser("diff", help="show differences between two trees")
    p.add_argument("source"); p.add_argument("target")

    p = sub.add_parser("sync", help="sync source onto target")
    p.add_argument("source"); p.add_argument("target")
    p.add_argument("--delete", action="store_true", help="delete orphans in target")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--ignore", action="append", default=[])
    p.add_argument("--json", action="store_true", help="emit JSON report")
    p.add_argument("--markdown", action="store_true", help="emit Markdown report")

    p = sub.add_parser("verify", help="exit 0 iff trees are identical")
    p.add_argument("source"); p.add_argument("target")

    p = sub.add_parser("dedup", help="chunk deduplication stats for a tree")
    p.add_argument("root")

    p = sub.add_parser("init-config", help="write a starter config file")
    p.add_argument("path")
    p.add_argument("--source", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--delete", action="store_true")

    sub.add_parser("health", help="print API health as JSON")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "scan":
            manifest = build_manifest(args.root, ignore=args.ignore)
            if args.out:
                manifest.save(args.out)
            print(json.dumps(manifest.summary(), indent=2))
            return 0
        if args.command == "diff":
            result = diff_manifests(build_manifest(args.source),
                                    build_manifest(args.target))
            print(json.dumps(result.to_dict(), indent=2))
            return 0 if result.is_identical else 1
        if args.command == "sync":
            config = SyncConfig(source=args.source, target=args.target,
                                delete_orphans=args.delete, dry_run=args.dry_run,
                                ignore=args.ignore)
            report = SyncEngine(config).sync()
            if args.json:
                print(json.dumps(report.to_dict(), indent=2))
            elif args.markdown:
                print(report.to_markdown())
            else:
                print(report.to_text())
            return 0 if report.ok else 1
        if args.command == "verify":
            identical = diff_manifests(build_manifest(args.source),
                                       build_manifest(args.target)).is_identical
            print("identical" if identical else "different")
            return 0 if identical else 1
        if args.command == "dedup":
            index = DedupIndex()
            index.add_manifest(build_manifest(args.root))
            print(json.dumps(index.stats(), indent=2))
            return 0
        if args.command == "init-config":
            SyncConfig(source=args.source, target=args.target,
                       delete_orphans=args.delete).save(args.path)
            print(f"wrote {args.path}")
            return 0
        if args.command == "health":
            print(json.dumps(FileSyncAPI().health(), indent=2))
            return 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
