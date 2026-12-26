# DriveX — API Documentation

All endpoints are served under `/api/v1` (except `/health` at the root). Interactive OpenAPI docs are available at `/docs` in development and automatically disabled when `APP_ENV=production` and `DEBUG=false`.

## 1. Health & Authentication
- `GET /health` — Liveness & database readiness probe (`200 OK` or `503 Service Unavailable`).
- `POST /api/v1/auth/login` — Authenticate with email + password; returns `access_token`, `refresh_token`, and `user`.
- `POST /api/v1/auth/register` — Public student self-registration (cannot create Admin/Instructor accounts).
- `POST /api/v1/auth/refresh` — Rotate refresh token for a new token pair (with reuse detection).
- `POST /api/v1/auth/logout` — Revoke current access token `jti` and refresh token.
- `GET /api/v1/auth/me` — Return authenticated user profile.

## 2. Dashboards & Analytics
- `GET /api/v1/dashboards/admin` & `GET /api/v1/dashboards/admin/analytics?range=7d|30d|6m|1y` — Admin-only KPIs and charts.
- `GET /api/v1/dashboards/instructor` & `GET /api/v1/dashboards/instructor/analytics` — Instructor cohort-scoped metrics.
- `GET /api/v1/dashboards/student` & `GET /api/v1/dashboards/student/portal` — Student overview, progress, lessons, payments, and licence status.
- `GET /api/v1/dashboards/exams/analytics` — Theory & practical pass rates, course/monthly/instructor breakdowns (Admin: all; Instructor: assigned cohort).

## 3. Students, Documents & Courses
- `GET / POST /api/v1/students`, `GET / PATCH /api/v1/students/{id}`, `GET / PATCH /api/v1/students/me`
- `GET /api/v1/students/me/documents` — Student's own uploaded documents and verification status.
- `GET /api/v1/students/documents/queue` — Admin/Instructor document verification queue.
- `POST /api/v1/students/{id}/documents`, `PATCH /api/v1/students/{id}/documents/{doc_id}/verify`, `GET /api/v1/students/{id}/documents/{doc_id}/download`
- `GET / POST / PATCH /api/v1/courses`, `GET / POST / PATCH /api/v1/enquiries`

## 4. Instructors, Fleet, Bookings & Finance
- `GET / POST / PATCH /api/v1/instructors`, assignments, attendance, leaves, and salaries.
- `GET / POST / PATCH /api/v1/vehicles`, compliance documents, and `GET /api/v1/vehicles/fleet-dashboard` (Admin).
- `GET /api/v1/vehicles/incidents`, `POST /api/v1/vehicles/{id}/incidents`, `PATCH /api/v1/vehicles/incidents/{id}`, `GET /api/v1/vehicles/incidents/{id}/photo`
- `GET / POST / PATCH /api/v1/bookings` (conflict-safe booking, rescheduling, cancellation, completion).
- `GET / POST /api/v1/finance/invoices`, payments, adjustments, and `GET /api/v1/finance/invoices/{id}/gst-summary` (CGST+SGST / IGST).

## 5. RTO, Reminders & Intelligence
- `GET / POST / PATCH /api/v1/rto/...` & `GET /api/v1/rto/expiries?within_days=30`
- `GET /api/v1/admin/reminders` & `POST /api/v1/admin/reminders/run` (Admin-only reminder logs and manual sweep).
- `GET / POST /api/v1/intelligence/...` (read-only OBD-II health/DTCs and restricted AI Business Assistant).
- `GET / POST /api/v1/virtual-coach/...`, `/api/v1/learning/...`, `/api/v1/driving-analysis/...`
