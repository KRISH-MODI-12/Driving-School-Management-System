"""Phase 12.4 tests: PostgreSQL enum deduplication, offline DDL compilation, and SQLite migration chain."""

import glob
import re
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_mock_engine

from app.core.database import Base
from app.models import (  # noqa: F401
    announcement,
    booking,
    course,
    driving_analysis,
    finance,
    instructor,
    intelligence,
    learning,
    progress,
    rto,
    student,
    user,
    vehicle,
    virtual_coach,
)


def test_no_duplicate_enum_creation_across_alembic_migrations() -> None:
    """Every named PostgreSQL Enum type must be created at most once across all migrations."""
    versions_dir = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    created_counts: dict[str, int] = {}

    for path_str in sorted(glob.glob(str(versions_dir / "*.py"))):
        txt = Path(path_str).read_text(encoding="utf-8")
        for m in re.finditer(r"(?:sa\.Enum|postgresql\.ENUM)\(([^)]*)\)", txt):
            inner = m.group(1)
            name_m = re.search(r"name=['\"]([^'\"]+)['\"]", inner)
            if not name_m:
                continue
            enum_name = name_m.group(1)
            if "create_type=False" in inner:
                continue
            created_counts[enum_name] = created_counts.get(enum_name, 0) + 1

    duplicates = {k: v for k, v in created_counts.items() if v > 1}
    assert duplicates == {}, f"Duplicate PostgreSQL enum creations found: {duplicates}"
    assert created_counts.get("vehicle_category") == 1
    assert created_counts.get("document_status") == 1
    assert created_counts.get("alert_severity") == 1


def test_postgresql_offline_metadata_ddl_compilation() -> None:
    """Static DDL check: verify Base.metadata compiles cleanly for PostgreSQL without duplicate types."""
    statements: list[str] = []

    def _dump(sql, *_args, **_kwargs) -> None:
        statements.append(str(sql.compile(dialect=mock_engine.dialect)))

    mock_engine = create_mock_engine("postgresql://", _dump)
    Base.metadata.create_all(mock_engine, checkfirst=False)

    create_type_stmts = [s.strip() for s in statements if "CREATE TYPE" in s]
    # Extract type names from CREATE TYPE <name> AS ENUM
    type_names = []
    for stmt in create_type_stmts:
        m = re.search(r"CREATE TYPE\s+([^\s(]+)", stmt)
        if m:
            type_names.append(m.group(1))
    assert len(type_names) == len(set(type_names)), f"Duplicate CREATE TYPE in metadata: {type_names}"
    assert len(statements) > 20


def test_sqlite_full_alembic_upgrade_downgrade_roundtrip(tmp_path: Path, monkeypatch) -> None:
    """Verify full Alembic chain (base -> head -> base -> head) on an isolated SQLite DB."""
    db_file = tmp_path / "alembic_roundtrip.db"
    backend_dir = Path(__file__).resolve().parents[1]
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")

    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        cfg = Config(str(backend_dir / "alembic.ini"))
        cfg.set_main_option("script_location", str(backend_dir / "alembic"))
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

        command.upgrade(cfg, "head")
        command.downgrade(cfg, "base")
        command.upgrade(cfg, "head")
        assert db_file.exists()
    finally:
        get_settings.cache_clear()
