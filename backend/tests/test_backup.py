import sqlite3

import pytest

from app.backup import BackupError, backup, restore
from app.config import get_settings
from app.database import SessionLocal
from app.models.category import Category

pytestmark = pytest.mark.skipif(
    not get_settings().database_url.startswith("sqlite"),
    reason="exercises the SQLite backup path; PostgreSQL needs pg_dump of the server's major",
)


def _categories() -> int:
    db = SessionLocal()
    try:
        return db.query(Category).count()
    finally:
        db.close()


def _add_category(name: str) -> None:
    db = SessionLocal()
    try:
        db.add(Category(name=name))
        db.commit()
    finally:
        db.close()


def _delete_categories() -> None:
    db = SessionLocal()
    try:
        db.query(Category).delete()
        db.commit()
    finally:
        db.close()


def test_backup_and_restore_round_trip(tmp_path):
    _add_category("Round Trip")
    dump = backup(tmp_path / "snapshot.sqlite3")

    assert dump.is_file() and dump.stat().st_size > 0

    _delete_categories()
    assert _categories() == 0

    restore(dump, force=True)

    db = SessionLocal()
    try:
        assert [c.name for c in db.query(Category).all()] == ["Round Trip"]
    finally:
        db.close()


def test_backup_refuses_an_empty_database(tmp_path, monkeypatch):
    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).close()
    monkeypatch.setattr("app.backup._database_url", lambda: f"sqlite:///{empty}")

    dest = tmp_path / "copy.sqlite3"
    with pytest.raises(BackupError, match="users"):
        backup(dest)

    assert not dest.exists()  # no unusable backup left behind


def test_backup_refuses_to_overwrite_an_existing_file(tmp_path):
    dump = tmp_path / "snapshot.sqlite3"
    dump.write_bytes(b"keep me")

    with pytest.raises(BackupError):
        backup(dump)

    assert dump.read_bytes() == b"keep me"


def test_restore_requires_force_and_rejects_non_backups(tmp_path):
    _add_category("Original")
    dump = backup(tmp_path / "snapshot.sqlite3")
    _delete_categories()

    with pytest.raises(BackupError, match="--force"):
        restore(dump)
    assert _categories() == 0  # refused before touching the database

    garbage = tmp_path / "garbage.dump"
    garbage.write_bytes(b"not a database")
    with pytest.raises(BackupError):
        restore(garbage, force=True)
    assert _categories() == 0

    restore(dump, force=True)
    assert _categories() == 1


def test_restore_rejects_a_database_without_totalsell_tables(tmp_path):
    stranger = tmp_path / "stranger.sqlite3"
    conn = sqlite3.connect(stranger)
    conn.execute("CREATE TABLE notes (body TEXT)")
    conn.commit()
    conn.close()

    with pytest.raises(BackupError, match="users"):
        restore(stranger, force=True)
