"""Create and restore validated backups of the Commerce OS data directory.

The backup uses SQLite's online backup API for a consistent store.db
snapshot, then archives the remaining data files without copying secrets into
the repository. Restore is intentionally explicit and rejects path traversal.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Iterable

FORMAT_VERSION = 1
MANIFEST_NAME = "manifest.json"
DATABASE_NAME = "store.db"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_member(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not name:
        raise ValueError(f"unsafe archive member: {name!r}")
    return path


def _iter_files(root: Path, excluded: set[Path]) -> Iterable[tuple[Path, str]]:
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.resolve() not in excluded:
            yield path, path.relative_to(root).as_posix()


def create_backup(data_dir: Path, archive: Path) -> Path:
    """Create a consistent ZIP backup and return its path."""

    source = Path(data_dir)
    if not source.is_dir():
        raise FileNotFoundError(f"data directory does not exist: {source}")
    archive = Path(archive)
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive_resolved = archive.resolve()

    with tempfile.TemporaryDirectory(prefix="fco-backup-") as temp_name:
        temp_dir = Path(temp_name)
        snapshot = temp_dir / DATABASE_NAME
        database = source / DATABASE_NAME
        if database.exists():
            with sqlite3.connect(database) as source_db, sqlite3.connect(snapshot) as target_db:
                source_db.backup(target_db)

        manifest = {
            "format": FORMAT_VERSION,
            "created_at": _utc_now(),
            "database": DATABASE_NAME if snapshot.exists() else None,
        }
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=2))
            excluded = {archive_resolved}
            if snapshot.exists():
                bundle.write(snapshot, DATABASE_NAME)
                excluded.update({
                    database.resolve(),
                    (source / f"{DATABASE_NAME}-wal").resolve(),
                    (source / f"{DATABASE_NAME}-shm").resolve(),
                })
            for path, relative in _iter_files(source, excluded):
                bundle.write(path, relative)
    return archive


def restore_backup(archive: Path, target_dir: Path, *, force: bool = False) -> Path:
    """Restore a validated backup into a directory and return that directory."""

    target = Path(target_dir)
    if target.exists() and any(target.iterdir()) and not force:
        raise FileExistsError(f"target is not empty: {target}")
    target.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(archive) as bundle:
        names = [_safe_member(info.filename) for info in bundle.infolist()]
        if PurePosixPath(MANIFEST_NAME) not in names:
            raise ValueError("backup manifest is missing")
        manifest = json.loads(bundle.read(MANIFEST_NAME))
        if manifest.get("format") != FORMAT_VERSION:
            raise ValueError("unsupported backup format")
        for info, relative in zip(bundle.infolist(), names):
            if info.is_dir() or relative == PurePosixPath(MANIFEST_NAME):
                continue
            destination = target.joinpath(*relative.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(info) as source, destination.open("wb") as output:
                shutil.copyfileobj(source, output)
    return target


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    backup = commands.add_parser("backup", help="create a ZIP backup")
    backup.add_argument("--data-dir", type=Path, required=True)
    backup.add_argument("--output", type=Path, required=True)
    restore = commands.add_parser("restore", help="restore a ZIP backup")
    restore.add_argument("--archive", type=Path, required=True)
    restore.add_argument("--target-dir", type=Path, required=True)
    restore.add_argument("--force", action="store_true", help="allow a non-empty target")
    return parser


def main() -> int:
    args = _parser().parse_args()
    if args.command == "backup":
        print(create_backup(args.data_dir, args.output))
    else:
        print(restore_backup(args.archive, args.target_dir, force=args.force))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
