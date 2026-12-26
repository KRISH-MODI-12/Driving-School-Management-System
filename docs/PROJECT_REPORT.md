# DriveX — AI-Powered Driving School Management System

---

## 1. Title Page

**Project Title:** DriveX — AI-Powered Driving School Management System  
**Degree / Program:** Bachelor of Science in Information Technology (BSc IT)  
**Submitted By:** `[STUDENT NAME]`  
**Enrollment / Roll Number:** `[ENROLLMENT NUMBER]`  
**Under the Guidance of:** `[PROJECT GUIDE NAME]`  
**Department:** Department of Information Technology  
**Institution:** `[COLLEGE / UNIVERSITY NAME]`  
**Academic Year:** `[ACADEMIC YEAR, e.g., 2025–2026]`

---

## 2. Certificate

> This is to certify that the project entitled **"DriveX — AI-Powered Driving School Management System"** is a bonafide work carried out by **`[STUDENT NAME]`** (Enrollment No.: **`[ENROLLMENT NUMBER]`**) in partial fulfillment of the requirements for the award of the degree of **Bachelor of Science in Information Technology** at **`[COLLEGE / UNIVERSITY NAME]`** during the academic year **`[ACADEMIC YEAR]`**.
>
> **Internal Guide:** `[PROJECT GUIDE NAME]`  
> **Head of Department:** `[HOD NAME]`  
> **External Examiner:** `[EXAMINER NAME]`

---

## 3. Declaration

I hereby declare that the project report entitled **"DriveX — AI-Powered Driving School Management System"** submitted to **`[COLLEGE / UNIVERSITY NAME]`** is an authentic record of my original work carried out under the supervision of **`[PROJECT GUIDE NAME]`**. The matter embodied in this report has not been submitted elsewhere for the award of any other degree or diploma.

**Signature:** ________________________  
**Name:** `[STUDENT NAME]`  
**Date:** `[SUBMISSION DATE]`

---

## 4. Acknowledgement

I express my sincere gratitude to **`[PROJECT GUIDE NAME]`** for their continuous guidance, technical feedback, and encouragement throughout the development of DriveX. I also thank the Head of Department, **`[HOD NAME]`**, and the faculty of **`[COLLEGE / UNIVERSITY NAME]`** for providing the academic environment and resources to complete this project.

---

## 5. Abstract

**DriveX** is a full-stack web platform built to digitize and streamline driving school operations, replacing paper registers and fragmented spreadsheets with a unified, role-based system. Built using **React 18, TypeScript, Vite, Tailwind CSS, Three.js, FastAPI, SQLAlchemy 2.0, PostgreSQL/SQLite, and Redis**, DriveX provides dedicated portals for **Administrators, Instructors, and Students**. The platform manages student registration, document verification, course enrollment, instructor scheduling, conflict-safe lesson booking, fleet compliance and breakdown reporting, GST-compliant invoicing, Indian RTO Learner's Licence (LL) and Driving Licence (DL) tracking, automated reminder sweeps, and examination analytics. In addition, DriveX integrates educational modules including an interactive **3D Right-Hand-Drive Virtual Coach**, a configurable **AI Driving Coach**, consent-gated **Computer Vision driving video analysis** (OpenCV, MediaPipe, pretrained YOLOv8n), and read-only **OBD-II Vehicle Intelligence**.

---

## 6. Introduction

Driving schools in India manage high-frequency daily operations involving learner enrollments, dual-control cars and two-wheelers, instructor schedules, vehicle compliance (RC, Insurance, PUC, Fitness), fee installments with GST, and multi-stage RTO licensing (Learner's Licence followed by Permanent Driving Licence). DriveX centralizes these workflows into one auditable platform with strict Role-Based Access Control (RBAC) and real-time data synchronization across all three portals.

---

## 7. Problem Statement

Manual driving school administration suffers from scheduling clashes (double-booked instructors or vehicles), unmonitored vehicle document expiries, manual fee/GST calculation errors, lack of visibility into student driving progress, missed RTO retest windows, and no structured way for learners to review theory or driving posture/habit feedback outside road hours.

---

## 8. Existing System

Conventional driving schools rely on physical registers, WhatsApp messages, and basic spreadsheets. These approaches lack automated conflict checking, role isolation, secure document storage, audit trails, GST invoice generation, and automated reminder deduplication.

---

## 9. Proposed System

DriveX replaces manual processes with a three-portal web application backed by a transactional REST API:
- **Admin Portal**: Full operational oversight, document verification queue, fleet & incident management, GST invoicing, RTO expiry tracking, automated reminders, and examination analytics.
- **Instructor Portal**: Cohort-scoped student management, attendance, lesson completion, practical skill assessments, and breakdown reporting.
- **Student Portal**: Self-service profile, document uploads, progress charts, lesson history, GST invoice printing, licence tracking, 3D Virtual Coach, and consent-gated AI/CV learning tools.

---

## 10. Project Objectives

1. Automate student registration, enquiry conversion, and secure document verification.
2. Prevent instructor and vehicle double-bookings using database-level transaction locking.
3. Separate tuition, GST (CGST+SGST / IGST), and government RTO fees on itemized invoices.
4. Track Indian LL/DL lifecycles, minimum 30-day wait rules, and expiry alerts.
5. Enforce strict RBAC, JWT rotation/revocation, and cohort isolation across portals.
6. Provide safe, educational 3D driving simulation and optional CV/AI learning assistance.

---

## 11. Project Scope

DriveX covers end-to-end driving school administration, scheduling, finance, RTO tracking, fleet maintenance/breakdowns, and educational simulation/CV analysis. Its AI and CV modules are strictly **educational assistance tools**—not autonomous driving software or automated RTO test evaluators.

---

## 12. Functional Requirements

- **Authentication & RBAC**: Login, student registration, JWT refresh rotation, logout revocation, role guards.
- **Student & Document Management**: Unique student codes (`STU-xxxxx`), profile updates, ID/Address/LL/DL uploads, Admin Approve/Reject with reasons.
- **Instructor & Fleet Management**: Working schedules, attendance, vehicle registration, compliance docs, breakdown reporting with photos.
- **Booking & Progress**: Conflict-safe scheduling, rescheduling, cancellation cutoffs, atomic lesson completion, skill assessments, theory tests.
- **Finance & GST**: Course fees, itemized invoices, partial/full payments, CGST+SGST vs IGST breakdown, printable tax invoice.
- **RTO, Reminders & Analytics**: LL/DL tracking, expiry classification (`expired`, `expiring_soon`, `valid`), automated daily-deduplicated reminders, examination pass-rate analytics.

---

## 13. Non-Functional Requirements

- **Security**: `bcrypt` password hashing, `HS256` JWTs, Redis-backed revocation & rate limiting, magic-byte upload validation, path-containment checks.
- **Reliability & Concurrency**: SQLite `BEGIN IMMEDIATE` / PostgreSQL `SELECT FOR UPDATE` booking locks; atomic lesson deductions.
- **Performance**: Route/module code-splitting (`React.lazy`), sub-40 ms warm API dashboard responses, memory-safe sequential CV frame sampling.
- **Portability**: Dual SQLite (dev) and PostgreSQL 16 (prod) compatibility via Alembic migrations (`9c8f9eaab366`).

---

## 14. Hardware Requirements

- **Developer / Demo Machine**: Modern 64-bit CPU (4+ cores), 8–16 GB RAM, 10 GB free disk space; optional NVIDIA GPU (e.g., RTX 2050 4 GB VRAM) for 3D rendering and optional GPU CV acceleration.
- **Cloud Staging Server**: 1–2 vCPU, 1–2 GB RAM, 10 GB persistent disk (`/var/data/drivex`), Managed PostgreSQL & Redis.

---

## 15. Software Requirements

- **OS**: Windows 10/11 (development) or Linux (cloud container)
- **Runtime**: Python 3.12, Node.js 18+, npm
- **Database & Cache**: SQLite 3 (dev) / PostgreSQL 16 (staging/prod), Redis 7
- **Browser**: Modern Chromium/Chrome, Edge, or Firefox with WebGL support (for 3D simulator)

---

## 16. Technology Stack

See [TECHNOLOGY_STACK.md](TECHNOLOGY_STACK.md) for the complete breakdown: React 18, TypeScript, Vite 6, Tailwind CSS, Recharts, Three.js / React Three Fiber, FastAPI, SQLAlchemy 2.0, Alembic, `psycopg` v3, Pydantic v2, Redis, OpenCV, MediaPipe, and Ultralytics YOLOv8n.

---

## 17. System Architecture

DriveX follows a decoupled SPA + REST API architecture with a service layer, ORM, Redis security/lock layer, and persistent file storage. Detailed diagrams are provided in [PROJECT_DIAGRAMS.md](PROJECT_DIAGRAMS.md) and [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md).

---

## 18. Database Design

DriveX uses 30+ normalized relational tables managed via Alembic (`9c8f9eaab366`), enforcing foreign keys (`ON DELETE RESTRICT` / `SET NULL` / `CASCADE`) and indexed lookups. See [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) and the ER Diagram in [PROJECT_DIAGRAMS.md](PROJECT_DIAGRAMS.md).

---

## 19. Module Descriptions

- **Admin Portal**: Overview analytics, Students & Document Verification, Instructors, Courses, Fleet & Breakdowns, Vehicle Intelligence, Finance & GST Invoices, Licence & RTO + Expiries, Automated Reminders, Examination Analytics.
- **Instructor Portal**: Cohort-scoped Overview, Schedule & Lessons, Driving Progress, AI & Progress Reports, 3D Simulator Review, Student Test Results, CV Driving Analysis, Vehicle Breakdowns, Examination Analytics, Assigned Students.
- **Student Portal**: Overview, My Profile & My Documents, Learning Progress, Driving Lessons, Skill Assessments, Attendance, Licence Status, Payments & Invoices (with GST print), AI Performance, AI Learning & Tests, Driving Analysis, Virtual Coach (3D).

---

## 20. AI and Computer Vision Implementation

- **Deterministic Analytics vs AI**: Dashboard charts (enrollment, revenue, pass rates) use SQLAlchemy queries—not ML.
- **Virtual Coach (3D)**: Interactive Three.js / React Three Fiber RHD Indian road simulator with 9 lessons and GLB assets.
- **AI Driving Coach (`backend/app/ai/provider.py`)**: Configurable `rule_based` provider (default) or Google `gemini` API (`gemini-2.0-flash`) with strict Pydantic output validation (`CoachChatOutput`).
- **Computer Vision (`backend/app/cv/pipeline.py`)**: Sequential low-VRAM pipeline (`drivex-cv-lite`) combining **MediaPipe Pose** (pretrained, head/posture/hand cues), **YOLOv8n** (`yolov8n.pt`, pretrained COCO object detector), and **OpenCV** (`HeuristicSeatbeltDetector`, `OpenCVRoadSceneAnalyzer`, frame quality/motion). *No custom neural network was trained from scratch.*
- **Vehicle Intelligence (`obd_adapter.py`, `business_assistant.py`)**: Strictly read-only OBD-II architecture (`MockOBDIIAdapter` for testing) and whitelisted RBAC-scoped business assistant tools.

---

## 21. Security Implementation

`bcrypt` password hashing, `HS256` JWT access + rotating refresh tokens with reuse detection, Redis-backed JTI revocation and sliding-window rate limiting, fail-closed `HTTP 503` when Redis is required but unavailable, strict RBAC cohort checks, magic-byte upload validation, path-containment checks, and CORS + HTTP security headers (`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`). See [SECURITY_DOCUMENTATION.md](SECURITY_DOCUMENTATION.md).

---

## 22. Testing Methodology

Testing combined automated **pytest** suites (unit, RBAC, concurrency, backup, live PostgreSQL 16, live Redis 7), **TypeScript static type-checking (`tsc --noEmit`)**, **Vite production bundling**, **SQLite database integrity SQL audits**, and **headless Chrome CDP end-to-end browser testing** across all three portals.

---

## 23. Test Results

- **Backend `pytest -q`** (with Docker PostgreSQL 16 & Redis 7 active): **62 passed, 0 skipped, 0 failed** (`93.20s`).
- **Frontend Build (`npm run build`)**: `tsc --noEmit && vite build` exited with code **0** (`6.20s`).
- **Database Integrity (`backend/drivex.db`)**: `0` foreign-key violations, `0` duplicate users/assignments, `0` orphaned records, `0` mismatched invoice balances.
- **Browser E2E (Headless Chrome CDP)**: Admin, Instructor, and Student workflows + logouts all passed with **`0` console errors** and **`0` failed requests**.

---

## 24. Advantages

- Eliminates double-booking conflicts and manual attendance/progress errors.
- Enforces strict privacy and cohort isolation between Admin, Instructors, and Students.
- Automates GST tax breakdown (CGST+SGST vs IGST) and daily-deduplicated compliance reminders.
- Supports both lightweight local SQLite and scalable cloud PostgreSQL + Redis deployments.

---

## 25. Limitations

- Live physical OBD-II hardware and live third-party SMS/email gateways are not connected; notifications are recorded as in-app `NotificationLog` entries.
- Pretrained YOLOv8n and MediaPipe models provide general visual cues and are not custom-trained on Indian traffic sign datasets.
- Render free-tier web instances use ephemeral filesystems; persistent storage requires a mounted disk or object storage.

---

## 26. Future Scope

- Integration with SMS/WhatsApp/Email delivery providers for external reminder dispatch.
- Object storage (S3/R2) integration for horizontally scaled multi-region file uploads.
- Fine-tuned Indian road-sign and driving-maneuver CV models.
- Live hardware OBD-II Bluetooth/Wi-Fi dongle ingestion for training vehicles.

---

## 27. Conclusion

DriveX successfully delivers a secure, reliable, and full-featured Driving School Management System integrating core operational workflows with modern educational 3D simulation, AI coaching, and computer vision analysis, verified across automated backend, database, security, and browser E2E tests.

---

## 28. References

1. FastAPI Documentation — https://fastapi.tiangolo.com/
2. SQLAlchemy 2.0 & Alembic Documentation — https://docs.sqlalchemy.org/
3. React & Vite Documentation — https://react.dev/ & https://vite.dev/
4. Three.js & React Three Fiber — https://threejs.org/
5. OpenCV, MediaPipe, and Ultralytics YOLOv8 Documentation
6. Central Motor Vehicles Rules (CMVR) / Indian RTO Licence Guidelines
