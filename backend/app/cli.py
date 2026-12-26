"""Management CLI for DriveX: database seeding, backup, and restore."""

import argparse
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.services.backup_service import (
    create_database_backup,
    list_database_backups,
    restore_database_backup,
)
from app.services.demo_seed_service import purge_demo_data, seed_demo_data


def cmd_seed_admin() -> int:
    """Create the initial admin user from environment variables if it does not exist."""
    settings = get_settings()
    if not settings.SEED_ADMIN_EMAIL or not settings.SEED_ADMIN_PASSWORD:
        print("Error: SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD must be set in .env.", file=sys.stderr)
        return 1
    if settings.SEED_ADMIN_PASSWORD == "CHANGE_ME_STRONG_ADMIN_PASSWORD":
        print("Error: Replace CHANGE_ME_STRONG_ADMIN_PASSWORD in .env before seeding.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == settings.SEED_ADMIN_EMAIL.lower()))
        if existing is not None:
            print(f"Admin account already exists for {existing.email} (id={existing.id}).")
            return 0
        admin = User(
            email=settings.SEED_ADMIN_EMAIL.lower(),
            full_name=settings.SEED_ADMIN_NAME,
            password_hash=hash_password(settings.SEED_ADMIN_PASSWORD),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"Seeded admin user id={admin.id} ({admin.email}).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="DriveX backend management CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("seed-admin", help="Seed initial admin user from .env")
    sub.add_parser("backup", help="Create a consistent SQLite database backup")
    sub.add_parser("list-backups", help="List available database backups")
    restore_p = sub.add_parser("restore", help="Restore database from a named backup file")
    restore_p.add_argument("filename", help="Backup filename inside BACKUP_DIR")
    sub.add_parser("seed-demo", help="Deterministically seed 100 demo students and 8 demo instructors")
    sub.add_parser("purge-demo", help="Remove only DEMO-marked records without touching real records")

    args = parser.parse_args()
    if args.command == "seed-demo":
        with SessionLocal() as db:
            summary = seed_demo_data(db)
        print(f"Demo seed complete: {summary}")
        return 0
    if args.command == "purge-demo":
        with SessionLocal() as db:
            summary = purge_demo_data(db)
        print(f"Demo purge complete: {summary}")
        return 0
    if args.command == "seed-admin":
        return cmd_seed_admin()
    if args.command == "backup":
        info = create_database_backup()
        print(f"Backup created: {info['filename']} ({info['size_bytes']} bytes)")
        return 0
    if args.command == "list-backups":
        for item in list_database_backups():
            print(f"{item['filename']}  {item['size_bytes']} bytes  {item['modified_at']}")
        return 0
    if args.command == "restore":
        target = restore_database_backup(args.filename)
        print(f"Database restored to {target}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
