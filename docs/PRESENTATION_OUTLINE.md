# DriveX — 15-Slide Presentation Outline

---

## Slide 1: Project Title
- **DriveX — AI-Powered Driving School Management System**
- BSc IT Final Year Project | `[STUDENT NAME]` (`[ENROLLMENT NUMBER]`) | Guide: `[PROJECT GUIDE NAME]` | `[COLLEGE / UNIVERSITY NAME]`

## Slide 2: Problem Statement
- Manual paper registers and spreadsheets cause double-booked instructors/vehicles, missed insurance/PUC/licence expiries, GST billing errors, and zero visibility into learner progress.

## Slide 3: Objectives
- Digitize student lifecycle, scheduling, GST billing, fleet compliance, and RTO LL/DL tracking.
- Enforce strict RBAC across Admin, Instructor, and Student portals.
- Integrate safe educational 3D simulation, AI coaching, and CV driving analysis.

## Slide 4: Existing vs. Proposed System
- Comparison table: Paper/Excel (no conflict lock, no RBAC, manual GST, no reminders) vs. **DriveX** (ACID booking locks, JWT + Redis RBAC, automated CGST/SGST/IGST, daily-deduplicated reminders, 3D + CV learning).

## Slide 5: System Architecture
- React + TypeScript + Vite SPA → FastAPI + Uvicorn REST API → SQLAlchemy 2.0 ORM → SQLite/PostgreSQL 16 + Redis 7 + Persistent Disk (`/var/data/drivex`).

## Slide 6: Technology Stack
- **Frontend**: React 18, TypeScript, Vite 6, Tailwind CSS, Recharts, Three.js / R3F.
- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic (`9c8f9eaab366`), `psycopg` v3, `bcrypt`, `PyJWT`, Redis.
- **Optional CV/AI**: OpenCV, MediaPipe Pose, pretrained YOLOv8n (`yolov8n.pt`), Google Gemini API / `rule_based` fallback.

## Slide 7: Database Design
- 30+ normalized tables, foreign-key integrity (`0` violations), dual SQLite/PostgreSQL compatibility, Alembic migration head `9c8f9eaab366`.

## Slide 8: Main Modules (Three Portals)
- **Admin**: Overview analytics, Document Verification, Fleet & Breakdowns, GST Invoices, Licence Expiries, Automated Reminders, Examination Analytics.
- **Instructor**: Cohort-scoped students (35/33/33), Lessons, Attendance, Progress, Skill Assessments, Breakdowns.
- **Student**: Profile & Docs, Progress Graphs, Payments/GST, Licence Status, 3D Virtual Coach.

## Slide 9: AI, 3D Simulation & Computer Vision
- Clear distinction: SQL/Recharts = deterministic analytics; Three.js = 3D RHD Indian simulator; AI Coach = `rule_based` or Gemini with Pydantic guardrails; CV Pipeline = OpenCV + pretrained MediaPipe + pretrained YOLOv8n (educational only, instructor-reviewed).

## Slide 10: Security Architecture
- `bcrypt` hashing, `HS256` JWT + refresh rotation + reuse detection, Redis JTI revocation & rate limiting (fail-closed `503`), magic-byte upload checks, `AbortController` clean logout.

## Slide 11: Testing & Verification Results
- **Backend**: `62 passed, 0 skipped, 0 failed` (including live PostgreSQL 16 & Redis 7).
- **Frontend**: `tsc --noEmit && vite build` passed (exit `0`).
- **Browser E2E**: Admin, Instructor, Student portals + logouts passed with `0` console errors and `0` failed requests.

## Slide 12: Screenshots & Live Demo Flow
- Live walkthrough: Admin (Verify Doc + GST Invoice + Expiries) → Instructor 1 (Update Progress + Breakdown) → Student (See Updated Progress + 3D Simulator).

## Slide 13: Advantages
- Zero double-bookings, strict cohort privacy, instant GST tax invoices, automated compliance alerts, cloud-ready PostgreSQL/Redis support.

## Slide 14: Limitations & Future Scope
- Limitations: In-app reminders (no live SMS gateway yet), mock OBD-II adapter, pretrained CV models.
- Future Scope: WhatsApp/SMS gateway, S3/R2 object storage, fine-tuned Indian road-sign CV, multi-school SaaS tenancy.

## Slide 15: Conclusion & Thank You
- Summary of DriveX readiness for real-world driving school operations and questions from the evaluation panel.
