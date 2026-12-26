# DriveX Deployment & Security Preparation Guide

> **Note**: This document prepares DriveX for production deployment without deploying publicly.

## 1. Environment Variables & Secrets Checklist
Copy `.env.example` to `.env` and configure:
1. `APP_ENV=production` and `DEBUG=false`
2. `SECRET_KEY`: Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. In non-development mode (`APP_ENV != "development"`), `Settings.ensure_secret_key` rejects empty or placeholder keys at startup.
3. `DATABASE_URL`: Switch from SQLite to PostgreSQL (`postgresql+psycopg://<user>:<password>@<host>:5432/drivex`).
4. `CORS_ORIGINS`: Restrict strictly to your production HTTPS frontend origin(s), e.g., `https://drivex.example.com`.
5. `AI_API_KEY`: Keep strictly on the backend (never expose in `VITE_*` variables).
6. Never commit `.env`, `*.db`, `backend/backups/`, or `backend/storage/uploads/` (verified in `.gitignore`).

## 2. Database Migration & PostgreSQL Readiness
Run Alembic migrations against the target database before starting the API:
```bash
cd backend
alembic upgrade head
alembic check
```
- All monetary columns use `Numeric(10, 2)` / `Decimal` rather than floating-point arithmetic.
- Timezone-aware UTC timestamps are stored in the database and formatted for `SCHOOL_TIMEZONE` (`Asia/Kolkata`).

## 3. Authentication, RBAC & File Storage
- **JWT**: Short-lived access tokens (`ACCESS_TOKEN_EXPIRE_MINUTES=30`) + rotating refresh tokens (`REFRESH_TOKEN_EXPIRE_DAYS=7`) with reuse detection.
- **RBAC**: Enforced server-side via `require_roles(...)` and student ownership checks across all Phases 1–10 routers.
- **File Uploads**: Student, vehicle, licence documents, and CV driving videos are stored outside public web roots under `UPLOAD_DIR` using UUID filenames and strict extension/size validation.
- **Logging**: Sensitive fields (`SECRET_KEY`, passwords, `AI_API_KEY`, tokens) must never be logged. Security-critical admin and diagnostic actions are written to `AuditLog`.

## 4. Backups, Health Checks & Process Startup
- **Health Check**: `GET /api/v1/health` returns service status for load balancers/monitoring.
- **Backups**: Admin backup endpoints (`POST /api/v1/admin/backups`) and `BACKUP_RETENTION_COUNT` manage local SQLite snapshots; for PostgreSQL deployments, schedule `pg_dump` with encrypted off-host storage.
- **Backend Production Run** (behind TLS reverse proxy such as Nginx/Caddy):
  ```bash
  uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2
  ```
- **Frontend Production Build**:
  ```bash
  cd frontend
  npm ci
  npm run build
  ```
  Serve `frontend/dist/` via your static web server or CDN.
