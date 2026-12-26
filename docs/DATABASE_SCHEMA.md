# DriveX — Database Schema

DriveX uses SQLAlchemy 2.0 ORM models managed via Alembic (`backend/alembic/versions/`), verified on both **SQLite** (development) and **PostgreSQL 16** (staging/production).

## Core Domain Tables

| Domain | Tables | Key Relationships & Constraints |
| :--- | :--- | :--- |
| **Auth & Users** | `users`, `refresh_tokens`, `audit_logs` | `users.email` unique; `refresh_tokens.user_id -> users.id` with rotation & reuse revocation |
| **Students & CRM** | `students`, `student_documents`, `enquiries`, `courses`, `enrollments` | `students.user_id -> users.id`; `student_documents.student_id -> students.id`; `enrollments.(student_id, course_id)` |
| **Instructors** | `instructors`, `instructor_availabilities`, `instructor_leaves`, `instructor_attendances`, `student_instructor_assignments`, `instructor_salaries` | `student_instructor_assignments.(student_id, instructor_id)` enforces cohort scoping |
| **Fleet & Incidents** | `vehicles`, `vehicle_documents`, `vehicle_maintenances`, `vehicle_incidents` | `vehicle_incidents.vehicle_id -> vehicles.id` tracks severity, status, photo path, and repair cost |
| **Scheduling** | `bookings`, `driving_sessions`, `notification_logs` | `bookings.(student_id, instructor_id, vehicle_id)` with conflict-safe transaction locking; `notification_logs` stores daily-deduplicated reminders |
| **Finance & GST** | `invoices`, `invoice_items`, `payments`, `adjustments`, `extra_lesson_charges` | `invoices.student_id -> students.id`; `balance_due = max(0, total_amount - amount_paid)` |
| **Progress & Exams** | `driving_progress`, `skill_assessments`, `theory_tests` | Tracks completed lessons, practical hours, skill ratings, and theory pass/fail |
| **Licence & RTO** | `rto_offices`, `learner_licence_applications`, `driving_licence_applications`, `rto_tests` | Tracks LL/DL application status, issue/expiry dates, and retests |
| **AI, CV & OBD-II** | `virtual_coach_sessions`, `cv_analysis_jobs`, `vehicle_telemetry_snapshots`, `vehicle_dtcs`, `maintenance_alerts`, `fuel_logs` | Read-only OBD-II diagnostics & consent-gated CV job metadata |

## Migration Head
- Current Alembic head: `9c8f9eaab366` (`add_vehicle_incidents`), compatible with both SQLite and PostgreSQL 16 (shared named PostgreSQL `ENUM` types created once).
