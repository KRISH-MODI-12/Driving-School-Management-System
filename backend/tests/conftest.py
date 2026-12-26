"""Pytest fixtures for isolated SQLite test database and FastAPI TestClient."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base, get_db
from app.core.rate_limit import auth_rate_limiter
from app.core.security import hash_password
from app.main import app
from app.models.user import User, UserRole


@pytest.fixture()
def test_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_drivex.db"


@pytest.fixture()
def db_session(test_db_path: Path) -> Generator[Session, None, None]:
    engine = create_engine(
        f"sqlite:///{test_db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_conn, _rec) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    auth_rate_limiter.reset()
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded_users(db_session: Session) -> dict[str, User]:
    users = {
        "admin": User(
            email="admin.test@drivex.app",
            full_name="Test Admin",
            password_hash=hash_password("AdminPass!123"),
            role=UserRole.ADMIN,
            is_active=True,
        ),
        "instructor": User(
            email="instructor.test@drivex.app",
            full_name="Test Instructor",
            password_hash=hash_password("InstrPass!123"),
            role=UserRole.INSTRUCTOR,
            is_active=True,
        ),
        "student": User(
            email="student.test@drivex.app",
            full_name="Test Student",
            password_hash=hash_password("StudentPass!123"),
            role=UserRole.STUDENT,
            is_active=True,
        ),
    }
    for u in users.values():
        db_session.add(u)
    db_session.commit()
    for u in users.values():
        db_session.refresh(u)
    return users
