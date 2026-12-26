# DriveX — Project Overview

**DriveX** is a full-stack Driving School Management System designed to digitize and automate daily driving school operations, student lifecycle tracking, instructor scheduling, fleet & compliance management, GST-ready billing, Indian RTO/licence workflows, and educational AI/3D simulation tools.

## 1. Business Scope & Portals

DriveX serves three distinct user roles, each with a dedicated portal and strict Role-Based Access Control (RBAC):

1. **Admin Portal (`/admin`)**
   - School-wide KPIs, enrollment trends, monthly revenue, course distribution, and instructor performance analytics.
   - Student registration, enquiry conversion, and document verification (`Pending` / `Approved` / `Rejected` with remarks & re-upload).
   - Instructor profiles, schedules, attendance, and student-instructor assignments.
   - Course catalog management (`Two-Wheeler`, `Car Learner`, `Car + Licence`, `Refresher`) with configurable pricing and validity.
   - Fleet & vehicle management, compliance documents (RC, Insurance, PUC, Fitness), and breakdown/incident tracking.
   - Financial invoicing, payments, refunds/adjustments, and printable GST Tax Invoices (CGST+SGST / IGST).
   - Indian Learner's Licence (LL), Driving Licence (DL), RTO test tracking, and licence expiry alerts.
   - Automated notification & reminder sweeps, Vehicle Intelligence (OBD-II read-only diagnostics + AI Business Assistant), and Examination Analytics.
   - *Note*: Student webcam/CV detection labs are intentionally excluded from the Admin navigation.

2. **Instructor Portal (`/instructor`)**
   - Cohort-scoped dashboard showing **only assigned students** (`StudentInstructorAssignment`).
   - Daily lesson schedule, session completion, attendance check-in/check-out, practical driving progress, and skill assessments with remarks.
   - Vehicle breakdown/incident reporting with optional photo evidence.
   - Cohort-scoped Examination Analytics and 3D Simulator review.

3. **Student Portal (`/student`)**
   - Personal profile, enrolled course details, assigned instructor & vehicle, and learning progress graphs.
   - Document upload (`ID Proof`, `Address Proof`, `Learner's Licence`, `Driving Licence`) with live verification status and rejection-reason re-upload.
   - Lesson history, upcoming schedule, attendance, skill assessments, and instructor feedback.
   - Invoices, payment history, and printable GST Tax Invoices.
   - Educational modules: **Virtual Coach (3D)** (right-hand-drive Indian road simulator), **AI Driving Coach & Tests**, and **AI Driving Analysis** (consent-gated).

## 2. Core Data Flow Across Portals

1. **Admin** registers/approves a student, assigns a course, instructor, and vehicle, and verifies uploaded documents.
2. **Instructor** views the newly assigned student, conducts scheduled lessons, records attendance, logs practical hours, and submits skill assessments and remarks.
3. **Student** immediately sees updated course progress, completed lessons, skill ratings, instructor feedback, payment receipts, licence milestones, and automated reminders in their Student Dashboard.
