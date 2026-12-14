"""Database backup and restore for the compose PostgreSQL stack and the SQLite dev DB.

SQLite uses the stdlib online backup API; PostgreSQL shells out to pg_dump and
pg_restore, which ship in the backend image. Restore always needs ``--force``
because it replaces the live database.
"""

import argparse
import shutil
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from app.config import get_settings

BACKUPS_DIR = Path(__file__).resolve().parents[1] / "backups"


class BackupError(RuntimeError):
    """A backup or restore could not be completed safely."""


def _database_url() -> str:
    return get_settings().database_url


def _is_sqlite(url: str) -> bool:
    return url.startswith("sqlite")


def _sqlite_path(url: str) -> str:
    database = make_url(url).database
    if not database or database == ":memory:":
        raise BackupError("The configured SQLite database has no file to back up")
    return database


def _postgres_url(url: str) -> str:
    return make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)


def _run_tool(*args: str) -> None:
    tool = args[0]
    if shutil.which(tool) is None:
        raise BackupError(f"{tool} is not installed; it ships in the backend Docker image")
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        raise BackupError(f"{tool} failed: {result.stderr.strip()}")


def backup(dest: Path) -> Path:
    """Write a complete copy of the configured database to ``dest``."""
    url = _database_url()
    if dest.exists():
        raise BackupError(f"{dest} already exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if _is_sqlite(url):
        source = sqlite3.connect(_sqlite_path(url))
        target = sqlite3.connect(dest)
        try:
            source.backup(target)
        except sqlite3.Error as exc:
            raise BackupError(f"could not copy the SQLite database: {exc}") from exc
        finally:
            target.close()
            source.close()
        # A backup of an empty or foreign file would only be discovered at restore.
        try:
            _validate_sqlite(dest)
        except BackupError:
            dest.unlink(missing_ok=True)
            raise
    else:
        _run_tool("pg_dump", "--dbname", _postgres_url(url), "--format=custom", "--file", str(dest))
    return dest


def _validate_sqlite(path: Path) -> None:
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            check = conn.execute("PRAGMA integrity_check").fetchone()
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise BackupError(f"{path} is not a readable SQLite database: {exc}") from exc
    if not check or check[0] != "ok":
        raise BackupError(f"{path} failed SQLite integrity_check")
    if "users" not in tables:
        raise BackupError(f"{path} is not a TotalSell database (no users table)")


def restore(source: Path, *, force: bool = False) -> None:
    """Replace the configured database with ``source``. Destroying the live data needs ``force``."""
    url = _database_url()
    if not force:
        raise BackupError("restore replaces the live database; pass --force to confirm")
    if not source.is_file():
        raise BackupError(f"backup not found: {source}")
    if _is_sqlite(url):
        _validate_sqlite(source)
        target = sqlite3.connect(_sqlite_path(url))
        src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
        try:
            src.backup(target)
        except sqlite3.Error as exc:
            raise BackupError(f"could not restore into SQLite: {exc}") from exc
        finally:
            src.close()
            target.close()
    else:
        _run_tool("pg_restore", "--list", str(source))
        _run_tool(
            "pg_restore", "--dbname", _postgres_url(url), "--clean", "--if-exists",
            "--no-owner", "--no-privileges", "--exit-on-error", str(source),
        )


def prune(directory: Path, keep: int, suffix: str) -> list[Path]:
    """Delete the oldest ``totalsell-*`` backups so at most ``keep`` with ``suffix`` remain."""
    if keep < 1:
        raise BackupError("--keep must be at least 1; refusing to delete every backup")
    files = sorted(
        (path for path in directory.glob(f"totalsell-*{suffix}") if path.is_file()),
        key=lambda path: path.stat().st_mtime,
    )
    stale = files[:-keep]
    for path in stale:
        path.unlink()
    return stale


def _default_dest() -> Path:
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    suffix = ".sqlite3" if _is_sqlite(_database_url()) else ".dump"
    return BACKUPS_DIR / f"totalsell-{stamp}{suffix}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.backup", description="TotalSell database backup/restore")
    sub = parser.add_subparsers(dest="command", required=True)
    backup_parser = sub.add_parser("backup", help="write a backup into backend/backups")
    backup_parser.add_argument("--output", type=Path, help="file to write (default: backups/totalsell-<timestamp>)")
    backup_parser.add_argument("--keep", type=int, help="keep only this many backups in the output folder, oldest deleted")
    restore_parser = sub.add_parser("restore", help="replace the live database with a backup")
    restore_parser.add_argument("file", help="backup path, or a file name inside backend/backups")
    restore_parser.add_argument("--force", action="store_true", help="required: confirms the live database is replaced")
    args = parser.parse_args(argv)

    try:
        if args.command == "backup":
            written = backup(args.output or _default_dest())
            print(written)
            if args.keep is not None:
                print(f"pruned {len(prune(written.parent, args.keep, written.suffix))} old backup(s)")
        else:
            path = Path(args.file)
            restore(path if path.is_file() else BACKUPS_DIR / path, force=args.force)
            print(f"restored {args.file}")
    except BackupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
