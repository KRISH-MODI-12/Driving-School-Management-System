# DriveX — AI-Powered Driving School Management System

A full-stack, production-oriented Driving School Management Platform with three connected role-based portals (**Admin**, **Instructor**, and **Student**), built with **FastAPI**, **SQLAlchemy 2.0**, **Alembic**, **PostgreSQL / SQLite**, **Redis**, **React + TypeScript + Vite + Tailwind CSS**, **Three.js / React Three Fiber**, **OpenCV / YOLO / MediaPipe**, and a replaceable **Gemini / Rule-Based AI** layer.

---

## Core Modules & Features (Phases 1–12.6)

### 1. Role-Based Portals & Authentication
- Independent login experiences: `/student/login`, `/instructor/login`, `/admin/login`, and `/login` portal selector.
- JWT access + refresh-token rotation with reuse detection, `bcrypt` password hashing, and distributed Redis-backed JTI revocation & sliding-window rate limiting (with development in-memory fallback).
- Role-based access control (`admin`, `instructor`, `student`) and strict student/instructor data isolation.

### 2. Admin Management Portal
- Live operational metrics: registered students, active/expired enrollments, total revenue & pending payments, active/inactive courses, and instructors.
- Course catalog & pricing management (create, edit, activate/deactivate, remove, validity days).
- Student & enquiry management, QR student IDs, document verification, instructor profiles/attendance/salaries, vehicle & fleet management, bookings, invoices/payments, RTO/licence workflows, announcements, and SQLite backup/restore.

### 3. Instructor Workspace Portal
- Assigned students, today's sessions, upcoming & completed lessons, attendance, and weekly schedule.
- Practical driving skill assessments, session completion, remarks, and additional practice recommendations.
- **AI + Instructor Integration:** Side-by-side comparison of AI simulator/test/CV metrics with instructor practical evaluations.

### 4. Student Learning Portal
- **Course Management:** Browse courses, self-enroll, renew, upgrade, and track enrollment/expiry history.
- **AI Driving Analysis Lab:** Enrollment-gated, consent-verified browser `getUserMedia` camera diagnostics (OpenCV frame/motion, YOLO object detection, MediaPipe pose landmarks) processed strictly in memory with zero frame storage.
- **3D Virtual Driving Coach:** Interactive Three.js / React Three Fiber Indian RHD simulator with 9 distinct Indian road lessons, custom GLB vehicles (`indian_rhd_car.glb`, `auto_rickshaw.glb`, `indian_scooter.glb`, `motorcycle.glb`, `city_bus.glb`), animated driving instructor & pedestrians, `LEARN` / `WATCH` / `PRACTICE` modes, and deterministic scoring.
- **AI Learning & Tests:** Curated 10-topic Indian road-rule curriculum, timed/untimed MCQ tests (`5/10/20/30` questions), server-side grading, answer review, and SVG progress graphs.
- **AI Performance Analytics:** Grounded weekly/monthly performance reports, repeated mistake tracking, and personalized recommendations.

---

## Tech Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, `psycopg[binary]`, `redis`, `pytest`
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Three.js, React Three Fiber, `@react-three/drei`
- **CV / AI:** OpenCV (`opencv-python-headless`), Ultralytics YOLO, MediaPipe, replaceable Gemini / Rule-Based AI providers

---

## Local Setup & Installation

### 1. Environment Configuration
Copy the example environment file and configure your local secrets:
```bash
cp .env.example .env
```
> **Security:** Never commit `.env`, `.env.*` (except `.env.example`), `*.db`, `backups/`, `storage/`, `.venv/`, or `node_modules/`.

### 2. Backend Setup (Python 3.12)
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
```

Seed an initial Admin user (set `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD` in `.env` first):
```bash
python -m app.cli seed-admin
```

Start the backend API:
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173` (API docs at `http://127.0.0.1:8000/docs`).

---

## PostgreSQL & Redis (Production / Multi-Worker)

In non-development environments (`APP_ENV=production`), DriveX requires:
- `SECRET_KEY` (strong random secret)
- `DATABASE_URL` (e.g., `postgresql+psycopg://user:password@host:5432/drivex`)
- `REDIS_URL` (e.g., `redis://:password@host:6379/0`) with `REDIS_REQUIRED=true`

Run migrations against PostgreSQL:
```bash
alembic upgrade head
```

---

## Running Tests & Production Build

### Backend Tests
```bash
cd backend
.\.venv\Scripts\pytest.exe -q
```

### Frontend TypeScript Check & Production Build
```bash
cd frontend
npm run build
```
