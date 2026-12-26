# DriveX — Local Pilot Readiness & Testing Checklist

## 1. Verified Local Startup Commands

### Backend (FastAPI — Single-Worker Local Pilot)
```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
- Liveness probe: `http://127.0.0.1:8000/health` → `{"status":"ok","app":"DriveX","env":"development"}`

### Frontend (React + Vite)
- **Development mode** (live reload):
  ```powershell
  cd frontend
  npm run dev
  ```
- **Production preview** (after `npm run build`):
  ```powershell
  cd frontend
  npm run preview -- --host 127.0.0.1 --port 4173
  ```

---

## 2. Environment & Secret Hygiene
- `.gitignore` excludes `.env*` (except `.env.example`), `*.db`, `backend/backups/`, and `backend/storage/uploads/`.
- Copy `.env.example` to `.env` before seeding an Admin account, and replace `SECRET_KEY` and `SEED_ADMIN_PASSWORD` with strong local values. Never commit `.env` or expose `AI_API_KEY` in `VITE_*` variables.
- When `APP_ENV != "development"`, `Settings.ensure_secret_key` rejects empty or placeholder `SECRET_KEY` values at startup.

---

## 3. SQLite Database, Backup & Restore Procedures
- **Database path**: `backend/drivex.db` (SQLite with `PRAGMA foreign_keys=ON`, `WAL` mode, and `busy_timeout=5000`).
- **Backup directory**: `backend/backups/` (configurable via `BACKUP_DIR`, retention `BACKUP_RETENTION_COUNT=14`).
- **Create backup (CLI)**:
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m app.cli backup
  .\.venv\Scripts\python.exe -m app.cli list-backups
  ```
- **Create backup (Admin API)**: `POST /api/v1/admin/backups`
- **Restore verification**: Always test `restore_database_backup` against a **separate copy** of `drivex.db` (never overwrite an active production/pilot database without stopping the server and taking a pre-restore copy first).

---

## 4. Safe Demo Account Setup (Synthetic Data Only)
Do not use real customer names, phone numbers, emails, or licence numbers for pilot testing.
1. Set `SEED_ADMIN_EMAIL` (e.g., `demo.admin@drivex.app`), `SEED_ADMIN_PASSWORD`, and `SEED_ADMIN_NAME` in `.env`.
2. Run:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m app.cli seed-admin
   ```
3. Sign in as Admin and create synthetic pilot accounts via **Users & RBAC** / **Instructors** / **Students**:
   - **Instructor**: `demo.instructor@drivex.app` (create User with `instructor` role + matching Instructor profile & weekly availability)
   - **Student**: `demo.student@drivex.app` (create User with `student` role + matching Student profile)

---

## 5. Local Pilot Testing Checklist (10 Core Workflows)

- [ ] **1. Student Registration & Enrollment**: Register a synthetic student, generate QR student ID, enroll in `CAR_LEARNER` (₹7,500 / 20 lessons).
- [ ] **2. Instructor Assignment**: Register synthetic instructor with `car` qualification, set weekly availability, assign to student.
- [ ] **3. Vehicle Registration**: Register dual-control training car (`active`), upload valid PDF/image RC/Insurance document.
- [ ] **4. Lesson Booking & Completion**: Book a 45-minute lesson, verify double-booking is blocked (`409`), complete lesson, confirm `lessons_completed` increments once.
- [ ] **5. Payments & Invoices**: Create itemized invoice, issue invoice, record UPI/cash payment (`Decimal`), confirm balance updates cleanly.
- [ ] **6. Licence & RTO Management**: Add RTO office, create LL application, mark LL issued (verify 30-day wait & 6-month validity calculation).
- [ ] **7. AI Driving Coach**: Open Student → AI Driving Coach, load the 8 virtual lessons, test AI coach chat & 3D simulator (or WebGL fallback).
- [ ] **8. CV Driving Analysis**: Upload sample MP4 with explicit student consent, poll job completion, review observation as Instructor/Admin, test `POST /api/v1/driving-analysis/retention/cleanup` on expired test records.
- [ ] **9. Vehicle Intelligence**: Run `MockOBDIIAdapter` read (`POST /api/v1/intelligence/vehicles/{id}/obd-mock-read`), confirm DTCs start as `indication`, manually confirm/resolve.
- [ ] **10. AI Business Assistant**: Query fleet health & revenue as Admin, verify Instructor sees fleet health without revenue, and Student is scoped to own status.

---

## 6. Known Limitations
1. **Single-Worker In-Memory Rate Limiting & JWT Revocation**: `SlidingWindowRateLimiter` and `_REVOKED_ACCESS_JTIS` are process-local in-memory structures; they do not persist across restarts or share across multiple workers. Run the local pilot with **1 Uvicorn worker** (`--workers 1`).
2. **Manual CV Retention Cleanup**: Expired CV video cleanup (`POST /api/v1/driving-analysis/retention/cleanup`) is triggered manually by an Admin or external scheduler (no built-in background cron).
3. **No Live PostgreSQL Verification**: PostgreSQL `SELECT ... FOR UPDATE` and config validation were verified by inspection and unit tests only, not against a live PostgreSQL instance.
4. **No Physical OBD-II Hardware Verification**: Vehicle intelligence was tested with `MockOBDIIAdapter` and telemetry API ingestion only; no physical ELM327/CAN adapter was attached.
