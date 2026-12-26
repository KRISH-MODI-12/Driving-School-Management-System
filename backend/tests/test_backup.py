"""Phase 1 tests: SQLite database backup and restore."""

import sqlite3
from pathlib import Path

from app.core.config import get_settings
from app.services.backup_service import (
    create_database_backup,
    list_database_backups,
    restore_database_backup,
)


def test_sqlite_backup_and_restore(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "source.db"
    backup_dir = tmp_path / "backups"

    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
    conn.execute("INSERT INTO items (name) VALUES ('original')")
    conn.commit()
    conn.close()

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("BACKUP_DIR", str(backup_dir))
    get_settings.cache_clear()

    try:
        info = create_database_backup()
        assert Path(str(info["path"])).exists()
        assert len(list_database_backups()) == 1

        # Mutate live DB then restore from backup
        conn = sqlite3.connect(str(db_file))
        conn.execute("UPDATE items SET name = 'corrupted'")
        conn.commit()
        conn.close()

        restore_database_backup(str(info["filename"]))

        conn = sqlite3.connect(str(db_file))
        row = conn.execute("SELECT name FROM items WHERE id = 1").fetchone()
        conn.close()
        assert row == ("original",)
    finally:
        get_settings.cache_clear()
