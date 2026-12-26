# DriveX — Viva Examination Questions & Answers (66 Questions)

---

## 1. Project Introduction (Q1–Q6)

**Q1. What is DriveX?**  
DriveX is a full-stack Driving School Management System with three role-based portals (Admin, Instructor, Student), automating student enrollment, document verification, lesson scheduling, GST invoicing, RTO licence tracking, automated reminders, 3D driving simulation, and educational CV analysis.

**Q2. What real-world problems does DriveX solve?**  
It eliminates double-booked instructors/vehicles, unmonitored insurance/PUC/licence expiries, manual GST calculation errors, lack of student progress visibility, and missing audit trails.

**Q3. Why are there three separate portals?**  
To enforce least-privilege access: Admins manage school-wide operations, Instructors manage only their assigned student cohort, and Students view only their own records and learning tools.

**Q4. Why is AI Camera Lab excluded from the Admin Dashboard?**  
By design, Admin is focused on school management, while student camera/CV diagnostics live in the Student/Instructor learning workflow with explicit student consent.

**Q5. How does DriveX handle Indian driving school rules?**  
It models Right-Hand-Drive (RHD) vehicles, left-hand traffic in the 3D simulator, Indian courses (`Two-Wheeler`, `Car Learner`, `Car + Licence`, `Refresher`), INR currency, CGST+SGST / IGST, and Indian LL (`LL_MIN_WAIT_DAYS=30`, `LL_VALIDITY_MONTHS=6`) and DL workflows.

**Q6. What distinguishes demo data from genuine data in DriveX?**  
Demo records (such as the 100 `DEMO-STU-*` accounts) are flagged (`is_demo`) and visibly badged (`DEMO` / `SIMULATED DEMO DATA`) in the UI, and `DEMO_MODE` is strictly disabled when `APP_ENV != "development"`.

---

## 2. Frontend (Q7–Q12)

**Q7. Why did you choose React + TypeScript + Vite?**  
React provides component modularity, TypeScript catches type mismatches at compile time (`tsc --noEmit`), and Vite gives fast HMR in dev and optimized code-split bundles in production.

**Q8. How did you optimize the frontend bundle size?**  
Using `React.lazy` and `Suspense` in `App.tsx` and dashboards so heavy modules like `DrivingSimulator3D` (`~1 MB` Three.js bundle) are only downloaded when the user opens Virtual Coach.

**Q9. How does the frontend handle expired access tokens?**  
`apiFetchRaw` in `frontend/src/api/client.ts` intercepts `401` responses, uses a shared `refreshPromise` to call `/auth/refresh` once, updates stored tokens, and retries the failed request—or dispatches `AUTH_EXPIRED_EVENT` if refresh fails.

**Q10. How did you fix transient `401` errors during logout?**  
`AuthContext.logout()` calls `abortInflightRequests()` (via per-request `AbortController`s) and sets `isLoggingOut = true` before clearing tokens and calling `/auth/logout`, preventing in-flight panel requests from hitting revoked tokens.

**Q11. How are charts rendered in the dashboards?**  
Using **Recharts** (`LineChart`, `BarChart`, `PieChart`) wrapped in `ResponsiveContainer` fed by real backend SQL aggregations.

**Q12. How is client-side routing handled in cloud deployment?**  
Via `frontend/vercel.json` rewrites on Vercel and `frontend/public/_redirects` on Cloudflare Pages so deep links like `/admin/login` serve `index.html`.

---

## 3. Backend (Q13–Q18)

**Q13. Why FastAPI instead of Django or Flask?**  
FastAPI offers native async support, automatic Pydantic v2 request/response validation, dependency injection (`Depends(get_db)`, `Depends(get_current_user)`), and high performance under Uvicorn.

**Q14. How is the backend structured?**  
Layered architecture: `routers/` (HTTP endpoints), `services/` (business rules & transactions), `models/` (SQLAlchemy 2.0 ORM), `schemas/` (Pydantic DTOs), `core/` (config, DB, security, Redis, rate limit), `ai/`, and `cv/`.

**Q15. How does the automated reminder worker avoid duplicate alerts?**  
Two layers: (1) in `main.py`, `_reminder_worker` acquires a Redis lock (`drivex:reminder_sweep_lock`) so only one worker runs per interval; (2) in `reminder_service.py`, `_already_sent_today()` checks `NotificationLog` before inserting.

**Q16. How are unhandled exceptions prevented from leaking stack traces?**  
A global `@app.exception_handler(Exception)` in `main.py` logs the exception server-side and returns a generic `500 Internal server error.` JSON response.

**Q17. Why are `/docs` and `/redoc` disabled in production?**  
In `main.py`, when `APP_ENV == "production"` and `DEBUG == False`, `docs_url`, `redoc_url`, and `openapi_url` are set to `None` to reduce information exposure.

**Q18. How does `/health` work?**  
It executes `SELECT 1` against the database via `SessionLocal()` and returns `200 OK` (`{"status": "ok", "database": "ok"}`) or `503 Service Unavailable` if the DB is unreachable.

---

## 4. Database (Q19–Q24)

**Q19. Why support both SQLite and PostgreSQL?**  
SQLite enables zero-setup local development and offline demos, while PostgreSQL 16 provides production concurrency, connection pooling (`pool_size=10, max_overflow=20`), and `SELECT FOR UPDATE`.

**Q20. How does SQLite enforce foreign keys and concurrency?**  
In `database.py`, an SQLAlchemy `connect` listener sets `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, and `PRAGMA busy_timeout=5000`.

**Q21. How did you prevent booking double-bookings under concurrent requests?**  
In `booking_service.py`, SQLite executes `BEGIN IMMEDIATE` before checking overlapping slots, while PostgreSQL uses `SELECT ... FOR UPDATE` row locking.

**Q22. How are database schema changes managed?**  
Using **Alembic** migrations (`backend/alembic/versions/`), currently at head `9c8f9eaab366` (`add_vehicle_incidents`).

**Q23. What PostgreSQL migration issue did you solve in Phase 12.4?**  
Duplicate named PostgreSQL `ENUM` types (`vehicle_category`, `document_status`, `alert_severity`) were refactored so each enum type is created once and reused across migrations.

**Q24. How is invoice balance integrity maintained?**  
`Invoice` stores `subtotal_tuition`, `gst_total`, `govt_fee_total`, `discount_total`, `adjustment_total`, `total_amount`, `amount_paid`, and `balance_due = max(0, total_amount - amount_paid)`.

---

## 5. APIs (Q25–Q30)

**Q25. How is API versioning handled?**  
All domain routers are mounted under `API_V1_PREFIX` (`/api/v1`).

**Q26. How does the GST invoice endpoint compute CGST+SGST vs IGST?**  
In `finance.py` (`/finance/invoices/{id}/gst-summary`), `GST_SUPPLY_MODE` determines whether `gst_total` is split 50/50 into `cgst_amount` + `sgst_amount` (`intrastate`) or applied as `igst_amount` (`interstate`).

**Q27. How does `/api/v1/rto/expiries` classify licences?**  
It compares `expiry_date` against today and `within_days` (default 30) to classify LL and DL records as `expired`, `expiring_soon`, or `valid`.

**Q28. How does `/api/v1/dashboards/exams/analytics` handle role scoping?**  
Admins see school-wide theory and practical pass rates; Instructors only see metrics computed from students actively assigned to them; Students receive `403 Forbidden`.

**Q29. How are vehicle breakdowns reported and tracked?**  
Via `POST /api/v1/vehicles/{id}/incidents` (with optional photo upload and `mark_unavailable=true` auto-updating vehicle status) and `PATCH /api/v1/vehicles/incidents/{id}` for repair status and costs.

**Q30. How does the frontend avoid N+1 or slow dashboard loads?**  
Backend dashboard endpoints aggregate counts and chart series in dedicated queries (`8–20 ms` warm local latency) and frontend tabs load lazily on demand.

---

## 6. Authentication & Security (Q31–Q38)

**Q31. How are passwords stored?**  
Hashed with `bcrypt` and a unique per-user salt; plaintext passwords are never stored or returned.

**Q32. What is refresh token rotation and reuse detection?**  
Each `/auth/refresh` call invalidates the old refresh token and issues a new pair. If a previously rotated token is replayed, the server revokes the user's active refresh tokens to stop session hijacking.

**Q33. How does JWT revocation work across multiple backend workers?**  
When `logout` is called, the access token's `jti` is stored in **Redis** with TTL equal to its remaining lifetime, so all Uvicorn workers reject that token immediately.

**Q34. What happens if Redis goes down in production?**  
DriveX **fails closed** (`HTTP 503`) when `APP_ENV != "development"` or `REDIS_REQUIRED=true`, rather than silently disabling JWT revocation or rate limiting.

**Q35. Can a user register themselves as an Admin via `/auth/register`?**  
No. `POST /api/v1/auth/register` hardcodes `UserRole.STUDENT` and ignores any privileged role fields.

**Q36. How are uploaded files secured against malicious files and path traversal?**  
`upload_service.py` and `camera_lab_service.py` validate MIME types, verify **magic bytes** (e.g., JPEG `\xff\xd8\xff`, PNG `\x89PNG`), enforce file size limits, generate UUID filenames, and verify resolved paths stay inside `UPLOAD_DIR`.

**Q37. How is CORS configured?**  
`CORSMiddleware` restricts origins to `settings.cors_origins_list` (no wildcard `*` in production) and restricts methods/headers.

**Q38. How does the AI Business Assistant avoid SQL injection?**  
It never accepts or executes raw SQL. Instead, `query_business_assistant` routes questions to whitelisted, RBAC-scoped Python/ORM helper functions.

---

## 7. AI & Machine Learning (Q39–Q46)

**Q39. What is the difference between AI, Machine Learning, Deep Learning, Computer Vision, Generative AI, and Rule-Based Systems?**  
- **Artificial Intelligence (AI)**: Broad field of building systems that perform tasks associated with human intelligence.
- **Machine Learning (ML)**: Subset of AI where models learn patterns from data instead of explicit rules.
- **Deep Learning (DL)**: Subset of ML using multi-layer neural networks (e.g., CNNs/Transformers like YOLOv8).
- **Computer Vision (CV)**: Field enabling computers to extract meaning from images/video (uses both classical image processing and DL).
- **Generative AI**: Models (like Gemini LLMs) that generate new text/content from prompts.
- **Rule-Based Systems**: Deterministic `if/else` or threshold logic programmed by humans (e.g., `rule_based` coach fallback, GST calculation, booking validation).

**Q40. Which parts of DriveX use actual AI/DL inference vs deterministic code?**  
- **Deterministic / Rule-Based**: Admin/Instructor/Student analytics charts, exam pass percentages, booking conflict checks, reminder sweeps, `rule_based` AI coach fallback, and `HeuristicSeatbeltDetector`.
- **Pretrained Deep Learning Inference**: **YOLOv8n** (`yolov8n.pt`) for road object detection and **MediaPipe Pose** for driver skeletal/pose landmarks.
- **Generative AI (Optional)**: Google **Gemini API** (`gemini-2.0-flash`) when `AI_PROVIDER=gemini` and `AI_API_KEY` are configured.

**Q41. Did you train any ML/DL model from scratch?**  
No. DriveX uses **pretrained** `yolov8n.pt` and **pretrained** MediaPipe Pose models, combined with custom OpenCV heuristics and rule-based event logic.

**Q42. How does the AI Driving Coach guarantee safe, valid responses?**  
Responses from either `rule_based` or `gemini` are validated through Pydantic (`CoachChatOutput`, `CoachFeedbackOutput`), restricting `recommended_lesson_code` and `expected_action` to allowlisted simulator constants and appending a safety disclaimer.

**Q43. Why keep `rule_based` as the default `AI_PROVIDER`?**  
So the system works deterministically offline and during grading/demos without requiring paid external API keys.

**Q44. How is AI usage protected from abuse?**  
AI generation endpoints are protected by a Redis sliding-window rate limiter (`check_and_record_ai_rate_limit`).

**Q45. How does the 3D Virtual Coach work?**  
It is an interactive Three.js / React Three Fiber simulation (not an ML model) with 9 Indian driving lessons, RHD car physics/steering, and `LEARN / WATCH / PRACTICE` modes.

**Q46. Why is Vehicle Intelligence's OBD-II module strictly read-only?**  
To guarantee safety: DriveX never writes to vehicle ECUs or clears Diagnostic Trouble Codes (DTCs) automatically, and `MockOBDIIAdapter` leaves unavailable sensors as `None` rather than fabricating telemetry.

---

## 8. Computer Vision (Q47–Q52)

**Q47. What does OpenCV do in DriveX?**  
OpenCV (`opencv-python-headless`) decodes sampled video frames and images (`cv2.imdecode`), resizes frames (`CV_PROCESS_WIDTH=640`), checks brightness/motion quality, and powers `HeuristicSeatbeltDetector` and `OpenCVRoadSceneAnalyzer`.

**Q48. What does MediaPipe do in DriveX?**  
`LazyMediaPipePoseEstimator` extracts upper-body skeletal landmarks (shoulders, nose/ears, wrists) so `PoseDriverOrientationAnalyzer` and `PoseSteeringHandAnalyzer` can estimate head orientation, posture, and hand position.

**Q49. What does YOLOv8 (`yolov8n.pt`) do in DriveX?**  
`LazyYoloObjectDetector` runs pretrained YOLOv8-nano inference on sampled frames to detect road objects (vehicles, pedestrians, traffic lights/signs) above `CV_CONFIDENCE_THRESHOLD`.

**Q50. Why is `DrivingVideoAnalysisPipeline` optimized for low VRAM (RTX 2050 4GB)?**  
It samples frames at `CV_SAMPLE_FPS=1.0`, resizes to `640px` width, runs detectors sequentially (not concurrently in memory), and supports CPU fallback (`CV_USE_GPU=false`).

**Q51. How is student privacy protected in CV Driving Analysis?**  
Video upload requires explicit `consent_granted=true`, videos are auto-purged after `CV_VIDEO_RETENTION_DAYS=30` (excluding active jobs), and Camera Lab frames are processed **in-memory only** with zero disk storage.

**Q52. Why are CV findings reviewed by an Instructor?**  
Because pretrained heuristics can have false positives/negatives under poor lighting; DriveX requires human instructor review (`InstructorAnalysisReview`) before findings guide training.

---

## 9. Testing (Q53–Q57)

**Q53. What automated tests exist in DriveX?**  
62 `pytest` tests covering auth/RBAC, concurrency, backups, PostgreSQL 16 migrations & transactions, Redis multi-worker revocation/rate-limiting, CV/AI safety, and Phases 2–12 + A–F workflows.

**Q54. What were your final backend and frontend test results?**  
`pytest -q` (with Docker PostgreSQL 16 & Redis 7 running): **62 passed, 0 skipped, 0 failed**. Frontend `tsc --noEmit && vite build`: **Exit 0**.

**Q55. How did you verify concurrency safety?**  
`test_post_audit_remediation.py` and `test_phase12_5_postgres_live.py` use `ThreadPoolExecutor` to fire concurrent booking and refresh-token rotation requests simultaneously.

**Q56. How did you verify the UI end-to-end?**  
Using an automated headless Chrome CDP script across Admin, Instructor, and Student portals, verifying all workflows and logouts with `0` console errors and `0` failed HTTP requests.

**Q57. How did you verify database integrity?**  
A read-only SQLite audit verified `0` foreign-key violations (`PRAGMA foreign_key_check`), `0` duplicate users/assignments, `0` orphaned rows, and `0` mismatched invoice balances.

---

## 10. Deployment (Q58–Q61)

**Q58. What is your cloud staging architecture?**  
Frontend SPA on Cloudflare Pages or Vercel; FastAPI backend on Render or Railway (`alembic upgrade head && uvicorn ...`); Managed PostgreSQL 16; Managed Redis 7; and a persistent disk mounted at `/var/data/drivex`.

**Q59. Why can't uploaded documents be stored on a free container's local disk?**  
Free container filesystems are ephemeral and wipe on redeploy/restart; `UPLOAD_DIR` and `BACKUP_DIR` must point to a mounted persistent volume or object storage.

**Q60. How does `DATABASE_URL` handle Render/Railway `postgres://` strings?**  
`Settings.normalize_database_url` in `config.py` automatically rewrites `postgres://` and `postgresql://` to `postgresql+psycopg://` for SQLAlchemy + psycopg v3.

**Q61. How do you verify a fresh cloud deployment?**  
Check `GET /health` (`200 OK`), verify `alembic current` is `9c8f9eaab366`, confirm `/docs` returns `404` in production, and test login/logout + file upload across restarts.

---

## 11. Limitations & Future Scope (Q62–Q66)

**Q62. What are the current limitations of DriveX?**  
In-app `NotificationLog` reminders instead of live SMS/WhatsApp gateways, mock OBD-II adapter instead of physical Bluetooth hardware, and pretrained (non-fine-tuned) CV models.

**Q63. How would you add SMS or Email notifications in the future?**  
Plug an SMTP or Twilio/MSG91 provider into `reminder_service.py` while keeping the existing daily deduplication and `NotificationLog` status tracking.

**Q64. Why did you separate `requirements-cv.txt` from `requirements.txt`?**  
PyTorch/Ultralytics/MediaPipe are heavy (~2+ GB); separating them lets the core web API deploy lightweight and fast on cloud PaaS tiers while keeping CV optional.

**Q65. What happens if `alembic upgrade head` is run twice?**  
Alembic tracks applied revisions in `alembic_version`, so re-running `upgrade head` is idempotent and performs no duplicate changes.

**Q66. If you had to scale DriveX to 50 driving schools, what would you add?**  
Multi-tenancy (`school_id` tenant isolation across tables), S3/R2 object storage for documents/videos, and dedicated Celery/RQ worker queues for CV processing.
