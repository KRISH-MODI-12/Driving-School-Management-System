# DriveX — System Architecture

## 1. High-Level Architecture

DriveX uses a decoupled **React + TypeScript SPA** frontend communicating over HTTPS/JSON with a **FastAPI** backend, backed by **PostgreSQL** (SQLite in local development), **Redis** for multi-worker security state and distributed locking, and **persistent disk storage** for uploaded documents and backups.

```text
+-----------------------------------+
|  Cloudflare Pages / Vercel (SPA)  |
|  React 18 + Vite + Tailwind       |
|  Three.js / R3F + Recharts        |
+-----------------+-----------------+
                  | HTTPS REST + JWT Bearer
                  v
+-----------------------------------+
|  Render / Railway (FastAPI)       |
|  Uvicorn + Pydantic v2            |
|  RBAC + Alembic + Reminder Worker |
+--------+-----------------+--------+
         |                 |
         v                 v
+----------------+  +---------------+
|  PostgreSQL 16 |  |   Redis 7     |
|  (Primary DB)  |  | JWT Revoke,   |
|                |  | Rate Limit,   |
|                |  | Sweep Lock    |
+----------------+  +---------------+
         |
         v
+-----------------------------------+
|  Persistent Disk (/var/data/drivex)|
|  Student Docs, Incident Photos,   |
|  CV Clips (retention), Backups    |
+-----------------------------------+
```

## 2. Frontend Architecture (`frontend/src/`)

- **Routing & Auth (`App.tsx`, `auth/AuthContext.tsx`)**:
  - Role-specific login routes (`/admin/login`, `/instructor/login`, `/student/login`) plus unified `/login`.
  - `ProtectedRoute` enforces client-side role guards; `AuthContext` manages JWT access/refresh tokens, automatic token refresh, and `AbortController`-based request cancellation on logout.
  - Heavy modules (`AdminDashboard`, `InstructorDashboard`, `StudentDashboard`, `DrivingSimulator3D`) are code-split via `React.lazy` and `Suspense`.
- **API Client (`api/client.ts`)**:
  - Centralized `apiFetchRaw` / `apiRequest` wrapper with `VITE_API_BASE_URL`, automatic 401 refresh-and-retry, and clean cancellation during logout.

## 3. Backend Architecture (`backend/app/`)

- **Entrypoint (`main.py`)**: FastAPI app with `lifespan` startup checks (`verify_redis_startup()`), background `_reminder_worker`, CORS middleware, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `HSTS` in production), global 500 exception handler, and `/health` probe.
- **Routers (`routers/`)**: 18 domain routers mounted under `/api/v1` (`auth`, `admin`, `dashboards`, `courses`, `students`, `enquiries`, `instructors`, `vehicles`, `bookings`, `finance`, `progress`, `rto`, `virtual_coach`, `driving_analysis`, `intelligence`, `camera_lab`, `learning`, `announcements`).
- **Services (`services/`)**: Business logic, concurrency locking (`BEGIN IMMEDIATE` on SQLite / `SELECT FOR UPDATE` on PostgreSQL), GST calculation, reminder deduplication, and CV/AI orchestration.
- **Models & Migrations (`models/`, `alembic/`)**: SQLAlchemy 2.0 ORM models with 13+ Alembic migrations supporting both SQLite and PostgreSQL.
