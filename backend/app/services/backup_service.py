"""Database backup and recovery utilities for SQLite (and PostgreSQL guidance)."""

import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from app.core.config import get_settings


def _resolve_sqlite_path(database_url: str) -> Path | None:
    if not database_url.startswith("sqlite:///"):
        return None
    raw_path = database_url.replace("sqlite:///", "", 1)
    parsed = urlparse(database_url)
    path_str = raw_path if raw_path else parsed.path
    return Path(path_str).resolve()


def create_database_backup() -> dict[str, str | int]:
    """Create a consistent online backup of the SQLite database and prune old backups."""
    settings = get_settings()
    backup_dir = Path(settings.BACKUP_DIR).resolve()
    backup_dir.mkdir(parents=True, exist_ok=True)

    db_path = _resolve_sqlite_path(settings.DATABASE_URL)
    if db_path is None:
        raise RuntimeError(
            "Automated in-app backup is configured for SQLite. For PostgreSQL, use pg_dump."
        )
    if not db_path.exists():
        raise FileNotFoundError(f"Database file not found at {db_path}")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_file = backup_dir / f"drivex_backup_{timestamp}.db"

    # Use SQLite's online backup API for crash-safe consistent snapshots even under WAL mode
    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(backup_file))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    # Enforce retention policy
    backups = sorted(backup_dir.glob("drivex_backup_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in backups[settings.BACKUP_RETENTION_COUNT :]:
        stale.unlink(missing_ok=True)

    return {
        "filename": backup_file.name,
        "path": str(backup_file),
        "size_bytes": backup_file.stat().st_size,
        "created_at": timestamp,
    }


def list_database_backups() -> list[dict[str, str | int]]:
    """List available database backups newest-first."""
    settings = get_settings()
    backup_dir = Path(settings.BACKUP_DIR).resolve()
    if not backup_dir.exists():
        return []
    backups = sorted(backup_dir.glob("drivex_backup_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "filename": b.name,
            "size_bytes": b.stat().st_size,
            "modified_at": datetime.fromtimestamp(b.stat().st_mtime, tz=timezone.utc).isoformat(),
        }
        for b in backups
    ]


def restore_database_backup(backup_filename: str) -> str:
    """Restore SQLite database from a named backup file (creates a safety pre-restore copy first)."""
    settings = get_settings()
    backup_dir = Path(settings.BACKUP_DIR).resolve()
    candidate = (backup_dir / backup_filename).resolve()
    if candidate.parent != backup_dir or not candidate.exists():
        raise FileNotFoundError(f"Backup '{backup_filename}' not found.")

    db_path = _resolve_sqlite_path(settings.DATABASE_URL)
    if db_path is None:
        raise RuntimeError("In-app restore is only supported for SQLite databases.")

    if db_path.exists():
        safety_copy = backup_dir / f"pre_restore_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.db"
        shutil.copy2(db_path, safety_copy)

    src_conn = sqlite3.connect(str(candidate))
    dst_conn = sqlite3.connect(str(db_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    return str(db_path)
