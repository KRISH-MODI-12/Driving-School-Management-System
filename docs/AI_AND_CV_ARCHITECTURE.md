# DriveX — AI, 3D Simulation & Computer Vision Architecture

This document distinguishes actual implemented AI/CV capabilities from standard SQL/ORM analytics and Recharts visualizations.

## 1. Analytics & Charts (Non-AI / Deterministic Database Queries)
- **Admin Overview, Instructor Overview, Student Learning Progress, and Examination Analytics** use SQLAlchemy aggregations over actual database records (`students`, `enrollments`, `payments`, `bookings`, `driving_sessions`, `skill_assessments`, `theory_tests`, `rto_tests`), rendered via Recharts. They do not use machine learning models.

## 2. Implemented AI & 3D Educational Modules

### A. Virtual Coach (3D) — Three.js / React Three Fiber
- **Location**: `frontend/src/components/simulator/` (`DrivingSimulator3D.tsx`, `CarModel3D.tsx`, `LessonEnvironments3D.tsx`, `AssetLoader3D.tsx`) + `backend/app/routers/virtual_coach.py`.
- **Capabilities**: Right-hand-drive (RHD) Indian road simulator with 9 lesson environments, **LEARN / WATCH / PRACTICE** modes, GLB vehicle & traffic assets (`indian_rhd_car.glb`, auto-rickshaw, scooter, motorcycle, city bus, instructor & pedestrians) with procedural fallbacks, and telemetry persistence.

### B. AI Driving Coach & MCQ Practice (`AI_PROVIDER`)
- **Location**: `backend/app/ai/` + `backend/app/routers/learning.py`.
- **Capabilities**: Configurable provider (`rule_based` deterministic fallback by default; optional Google `gemini` when `AI_PROVIDER=gemini` and `AI_API_KEY` is configured), protected by Redis-backed sliding-window rate limiting.

### C. Computer Vision Driving Analysis (`requirements-cv.txt`)
- **Location**: `backend/app/services/` + `backend/app/routers/driving_analysis.py` + `backend/app/routers/camera_lab.py`.
- **Capabilities**: Consent-gated post-session video analysis and Student Camera Lab diagnostics using **OpenCV** (`opencv-python-headless`), **MediaPipe**, and **YOLOv8** (`ultralytics` / `yolov8n.pt`) for observable driving cues (brightness, motion, object/lane/head-pose cues).
- **Safety Boundaries**: Explicitly educational only — not an autonomous driving system, medical monitor, or automated RTO test evaluator. All findings require instructor review.

### D. Vehicle Intelligence & AI Business Assistant
- **Location**: `backend/app/routers/intelligence.py`.
- **Capabilities**: Read-only OBD-II diagnostic architecture (with mock adapter for testing; never fabricates missing sensors or clears DTCs automatically) and a restricted, role-scoped AI Business Assistant that queries sanctioned backend services without unrestricted SQL or code execution.
