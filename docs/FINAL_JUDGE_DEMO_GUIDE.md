# DriveX — Final College Judge Demonstration Guide

---

## 1. Verified Demo Accounts (No Secrets Exposed)

All demo records are clearly badged (`DEMO` / `SIMULATED DEMO DATA`) to distinguish simulated records from genuine entries:

| Role | Portal URL | Demo Email | Cohort / Scope |
| :--- | :--- | :--- | :--- |
| **Admin** | `/admin/login` | `admin@drivex.app` | School-wide management (`103` students, `9` instructors, `8` vehicles) |
| **Instructor 1** | `/instructor/login` | `demo.instructor.01@demo.drivex.app` | `35` assigned students (including `STU-00006` / `demo.student@drivex.app`) |
| **Instructor 2** | `/instructor/login` | `demo.instructor.02@demo.drivex.app` | `33` assigned students |
| **Instructor 3** | `/instructor/login` | `demo.instructor.03@demo.drivex.app` | `33` assigned students |
| **Student** | `/student/login` | `demo.student@drivex.app` | `STU-00006` (linked to Instructor 1, `3` Driving Analysis reports) |

*(Use your locally configured pilot passwords; never store or display credentials in slides or public repositories.)*

---

## 2. Live Demonstration Sequence

### A. Admin Portal (`/admin/login`)
1. **Overview & Analytics**: Show KPI cards and Recharts graphs (Monthly Enrollment, Course Distribution, Revenue, Progress). Note that Student Camera Lab is intentionally excluded from Admin navigation.
2. **Students & Document Verification**: Open **Students & Enquiries → Document Verification** (`Pending` / `Approved` / `Rejected` with remarks & protected download).
3. **Instructor Management**: Open **Instructors** — highlight **Licence Expiry badges** (`Valid`/`Expired`), **Add Instructor** (with Joining Date, Notes, and available Primary Vehicle dropdown), **Edit**, and **Manage** (**Attendance + separate Teaching Hours**, **Assigned Students + Include History toggle**).
4. **Fleet & Vehicle Intelligence**: Show **Fleet & Vehicles** (including **Vehicle Breakdown & Incident Reporting**) and **Vehicle Intelligence** (read-only OBD-II health/DTCs + RBAC-scoped AI Business Assistant).
5. **Finance & GST Invoices**: Open **Finance & Invoices → GST Invoice** to show CGST+SGST / IGST breakdown and **Print / Save PDF**.
6. **Licence Expiries, Reminders & Exam Analytics**: Show **Licence & RTO → Licence Expiries**, **Notifications & Reminders**, and **Examination Analytics**, then **Sign Out**.

### B. Instructor Portal (`/instructor/login`)
1. Log in as **Instructor 1** (`demo.instructor.01@demo.drivex.app`). Show cohort isolation (`35` assigned students only).
2. Open **Schedule & Lessons**, **Driving Progress**, **CV Driving Analysis** (cohort-scoped jobs), **Vehicle Breakdowns**, and **Examination Analytics**, then **Sign Out**.

### C. Student Portal (`/student/login`)
1. Log in as `demo.student@drivex.app` (`STU-00006`).
2. Show **Overview**, **My Profile → My Documents**, **Learning Progress**, **Driving Lessons**, **Skill Assessments**, **Payments & Invoices → GST / Print**, and **Licence Management**.
3. Open **Driving Analysis** to show the `SIMULATED DEMO DATA` progression (`74 → 85 → 93`), skill breakdown chart, safety observations, improvement recommendations, and instructor feedback.
4. Open **Virtual Coach (3D)** to showcase the interactive Right-Hand-Drive Indian road simulator (`LEARN`, `WATCH`, `PRACTICE`).

---

## 3. End-to-End Cross-Portal Storyline
- **Admin** registers/approves a student, assigns a course, vehicle, and instructor, and verifies documents.
- **Instructor** conducts lessons, marks attendance, logs practical hours, and adds skill assessments/feedback.
- **Student** immediately sees updated progress, feedback, GST invoices, licence milestones, and reminders in their dashboard.

---

## 4. AI/CV & Security Talking Points for Judges
- **AI vs. Analytics**: Dashboard charts are deterministic SQLAlchemy queries. The **AI Driving Coach** uses a `rule_based` deterministic provider by default (or Google `gemini-2.0-flash` when configured) with Pydantic output guardrails. **Driving Analysis** combines **OpenCV**, pretrained **MediaPipe Pose**, and pretrained **YOLOv8n** (`yolov8n.pt`)—no custom model was trained from scratch, and simulated demo reports are explicitly badged `SIMULATED DEMO DATA`.
- **Security**: `bcrypt` hashing, `HS256` JWT + refresh rotation with reuse detection, Redis JTI revocation & fail-closed rate limiting, strict backend `portal_role` validation (`403` on portal mismatch), `AbortController` clean logout, and magic-byte upload validation.

---

## 5. Backup Plan if External Services Are Unavailable
- **If Gemini API / Internet is unavailable**: `AI_PROVIDER=rule_based` works 100% offline with zero external calls.
- **If Webcam is unavailable**: Use the **Driving Analysis** simulated demo reports and **3D Virtual Coach** offline.
- **If Cloud Staging is unavailable**: Run the verified local stack (`127.0.0.1:8000` + `127.0.0.1:5173` on SQLite `backend/drivex.db`).
