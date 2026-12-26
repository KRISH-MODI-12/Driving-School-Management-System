# DriveX — Security Documentation

## 1. Authentication & JWT Lifecycle
- **Password Hashing**: `bcrypt` via `passlib` / `bcrypt` with per-user salts.
- **JWT Tokens**: `HS256` signed access tokens (`ACCESS_TOKEN_EXPIRE_MINUTES=30`) with unique `jti` claims and rotating refresh tokens (`REFRESH_TOKEN_EXPIRE_DAYS=7`) stored hashed in `refresh_tokens`.
- **Rotation & Reuse Detection**: Refreshing rotates the token pair and revokes the previous refresh token. Presenting an already-rotated refresh token revokes the user's active refresh tokens.
- **Logout & Revocation**: `POST /api/v1/auth/logout` revokes both the refresh token and the active access token `jti` (stored in Redis when `REDIS_URL` is configured, with in-memory fallback in local single-worker development). On the frontend, `AuthContext.logout()` aborts in-flight requests via `AbortController` and clears stored tokens immediately.

## 2. Role-Based Access Control (RBAC)
- **Three Roles**: `admin`, `instructor`, `student`.
- **Registration Restriction**: `POST /api/v1/auth/register` always creates `student` accounts and cannot elevate privileges.
- **Cohort & Ownership Enforcement**:
  - Instructors can only view/manage students actively assigned to them (`student_instructor_assignments`), their cohort's bookings/assessments/exam analytics, and vehicle breakdowns.
  - Students can only access their own profile, documents, progress, lessons, invoices/GST summaries, and licence records.
  - Admin-only endpoints (`/admin/*`, `/vehicles/fleet-dashboard`, `/dashboards/admin*`) return `403 Forbidden` to non-admins.

## 3. Rate Limiting & Fail-Closed Production Semantics
- **Sliding-Window Rate Limiter**: Protects `/auth/login`, `/auth/register`, `/auth/refresh`, and AI generation endpoints using Redis sorted sets in production.
- **Fail-Closed Policy**: When `APP_ENV != "development"` or `REDIS_REQUIRED=true`, missing or unreachable Redis fails closed with `HTTP 503` rather than silently disabling revocation or rate limits.
- **Startup Validation**: `Settings` enforces a non-default `SECRET_KEY` and `REDIS_URL` in non-development environments; OpenAPI `/docs` and `/redoc` are disabled when `APP_ENV=production` and `DEBUG=false`.

## 4. File Upload & Storage Security
- **Validation**: Magic-byte verification, extension allowlists, strict size limits (`CV_MAX_VIDEO_MB`, document limits), sanitized filenames, and path-containment checks prevent directory traversal.
- **Authorized Downloads**: All document and incident photo downloads go through authenticated, role-scoped FastAPI endpoints (`GET /api/v1/students/{id}/documents/{doc_id}/download`, `GET /api/v1/vehicles/incidents/{id}/photo`) rather than public static serving.
