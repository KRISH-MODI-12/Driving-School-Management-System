# DriveX — Technology Stack

## Frontend
- **Framework**: React 18 with TypeScript (`tsc --noEmit`)
- **Build Tool**: Vite 6 (`vite build` with lazy-loaded route/module chunking)
- **Styling**: Tailwind CSS + Lucide React icons
- **Charts & Analytics**: Recharts (`LineChart`, `BarChart`, `PieChart`)
- **3D Simulator**: Three.js & React Three Fiber (`@react-three/fiber`, `@react-three/drei`) with GLB/GLTF assets
- **Client Routing**: React Router v6

## Backend
- **Runtime**: Python 3.12
- **Web Framework**: FastAPI + Uvicorn
- **ORM & Migrations**: SQLAlchemy 2.0 + Alembic
- **Validation & Config**: Pydantic v2 + `pydantic-settings`
- **Authentication**: JWT (`PyJWT` / `HS256` access + rotating refresh tokens) + `bcrypt` password hashing
- **Database Drivers**: SQLite (local development with WAL mode & `PRAGMA foreign_keys=ON`) and `psycopg[binary]` v3 (PostgreSQL 16 in staging/production)
- **Cache & Coordination**: Redis (`redis-py`) for shared JWT revocation, sliding-window auth/AI rate limiting, and distributed reminder worker locking

## Optional AI & Computer Vision (`requirements-cv.txt`)
- **AI Driving Coach / MCQ**: Configurable `AI_PROVIDER` (`rule_based` fallback or Google `gemini` via API key)
- **Computer Vision**: OpenCV (`opencv-python-headless`), MediaPipe, and YOLOv8 (`ultralytics` / `yolov8n.pt`) for optional offline/post-session video analysis and camera lab diagnostics

## Testing & Verification
- **Backend**: `pytest` (unit, RBAC, concurrency, backup, PostgreSQL, and Redis integration suites)
- **Frontend**: TypeScript (`tsc --noEmit`), Vite production build, and headless Chrome CDP E2E verification
