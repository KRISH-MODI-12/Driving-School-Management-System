# DriveX System Architecture (Phases 1–10)

## 1. Overview
DriveX is a modular full-stack Driving School Management System built with:
- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic
- **Database**: SQLite for local development (`drivex.db`), PostgreSQL-ready via `DATABASE_URL`
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Three.js / React Three Fiber (Phase 8)
- **AI & Computer Vision**: Replaceable AI provider interface (`rule_based` / `gemini`), OpenCV + MediaPipe + Ultralytics YOLO (optional CPU-fallback pipeline in Phase 9), and read-only OBD-II + RBAC-scoped AI Business Assistant (Phase 10)

## 2. Backend Module Layout (`backend/app/`)
- `core/`: `config.py` (Pydantic Settings), `database.py` (SQLAlchemy engine & session), `security.py` (Argon2/bcrypt password hashing, JWT access/refresh tokens with rotation & reuse detection), `dependencies.py` (`get_current_user`, `require_roles`), `audit.py` (security & operational audit logging)
- `models/`:
  - Phase 1: `user.py` (`User`, `RefreshToken`, `AuditLog`)
  - Phase 2: `student.py` (`Student`, `Course`, `Enrollment`, `Enquiry`, `StudentDocument`)
  - Phase 3: `instructor.py` (`Instructor`, `InstructorAvailability`, `InstructorLeave`, `InstructorAttendance`, `StudentInstructorAssignment`, `InstructorSalary`)
  - Phase 4: `vehicle.py` (`Vehicle`, `VehicleDocument`, `VehicleMaintenance`, `VehicleAssignment`, `VehicleFuelExpense`)
  - Phase 5: `booking.py` (`Booking`, `LessonSession`, `NotificationLog`)
  - Phase 6: `finance.py` (`Invoice`, `InvoiceItem`, `Payment`, `Refund`, `FinancialAdjustment`, `AdditionalLessonPurchase`), `progress.py` (`DrivingSkillAssessment`, `TheoryTestRecord`)
  - Phase 7: `rto.py` (`RTOOffice`, `LearnerLicenceApplication`, `PermanentLicenceApplication`, `RTOTestBooking`, `LicenceDocument`, `GovernmentFeeRecord`)
  - Phase 8: `virtual_coach.py` (`VirtualDrivingLesson`, `SimulatorSession`, `SimulatorPerformance`, `SimulatorMistake`, `AIFeedback`, `LessonProgress`)
  - Phase 9: `driving_analysis.py` (`DrivingVideo`, `VideoAnalysisJob`, `DrivingAnalysisResult`, `DrivingDetectionEvent`, `InstructorAnalysisReview`, `AnalysisModelVersion`)
  - Phase 10: `intelligence.py` (`VehicleTelemetrySnapshot`, `VehicleDiagnosticCode`, `VehicleMaintenanceAlert`)
- `services/`: Business logic, atomic transactions, conflict prevention, deterministic simulator scoring, CV background processing, read-only OBD-II adapter (`obd_adapter.py`), and RBAC-scoped AI Business Assistant (`business_assistant.py`)
- `routers/`: Versioned REST API under `/api/v1`

## 3. Safety & Guardrail Boundaries
- **3D Simulator (Phase 8)**: Deterministic vehicle physics & scoring; AI cannot execute arbitrary scene commands or override official practical skill ratings.
- **Computer Vision (Phase 9)**: Educational observations only (`detected` / `not_detected` / `uncertain` / `insufficient_visibility`); requires explicit student consent and human instructor review; never auto-fails students or performs face recognition.
- **Vehicle Intelligence & AI Assistant (Phase 10)**:
  - `OBDIIAdapter` / `MockOBDIIAdapter` are strictly **read-only**.
  - Unavailable sensors remain `None` (never fabricated).
  - DTCs are recorded as `indication` until a human technician marks `confirmed_fault` or `resolved` (never auto-cleared, no ECU write commands).
  - `query_business_assistant` uses whitelisted read-only ORM queries scoped to `actor.role` — no raw SQL, filesystem access, or code execution.
