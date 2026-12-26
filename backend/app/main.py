"""DriveX FastAPI application entrypoint."""

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.redis_client import verify_redis_startup
from app.routers import admin, announcements, auth, bookings, camera_lab, courses, dashboards, driving_analysis, enquiries, finance, instructors, intelligence, learning, progress, rto, students, vehicles, virtual_coach

settings = get_settings()

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("drivex.app")


async def _reminder_worker():
    from app.core.redis_client import get_redis_client
    from app.services.reminder_service import run_automated_reminders

    interval_sec = max(60, settings.REMINDER_INTERVAL_MINUTES * 60)
    while True:
        try:
            should_run = True
            try:
                redis_client = get_redis_client()
                if redis_client is not None:
                    should_run = bool(
                        redis_client.set("drivex:reminder_sweep_lock", "1", nx=True, ex=max(30, interval_sec - 5))
                    )
            except Exception:
                # If Redis check fails transiently, fall back to DB-level daily deduplication
                should_run = True

            if should_run:
                with SessionLocal() as db:
                    run_automated_reminders(db)
        except Exception as exc:
            logger.warning("Background reminder sweep failed: %s", type(exc).__name__)
        await asyncio.sleep(interval_sec)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    verify_redis_startup()
    bg_task = None
    if settings.ENABLE_BACKGROUND_REMINDERS and "PYTEST_CURRENT_TEST" not in os.environ:
        bg_task = asyncio.create_task(_reminder_worker())
    try:
        yield
    finally:
        if bg_task is not None:
            bg_task.cancel()


is_prod_locked = settings.APP_ENV == "production" and not settings.DEBUG
app = FastAPI(
    title=f"{settings.APP_NAME} API",
    version="0.1.0",
    description="AI-Powered Driving School Management System",
    lifespan=lifespan,
    docs_url=None if is_prod_locked else "/docs",
    redoc_url=None if is_prod_locked else "/redoc",
    openapi_url=None if is_prod_locked else "/openapi.json",
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Prevent internal stack traces or secrets from leaking in 500 responses."""
    logger.exception("Unhandled server exception: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error."},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if settings.APP_ENV == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)
app.include_router(dashboards.router, prefix=settings.API_V1_PREFIX)
app.include_router(courses.router, prefix=settings.API_V1_PREFIX)
app.include_router(students.router, prefix=settings.API_V1_PREFIX)
app.include_router(enquiries.router, prefix=settings.API_V1_PREFIX)
app.include_router(instructors.router, prefix=settings.API_V1_PREFIX)
app.include_router(vehicles.router, prefix=settings.API_V1_PREFIX)
app.include_router(bookings.router, prefix=settings.API_V1_PREFIX)
app.include_router(finance.router, prefix=settings.API_V1_PREFIX)
app.include_router(progress.router, prefix=settings.API_V1_PREFIX)
app.include_router(rto.router, prefix=settings.API_V1_PREFIX)
app.include_router(virtual_coach.router, prefix=settings.API_V1_PREFIX)
app.include_router(driving_analysis.router, prefix=settings.API_V1_PREFIX)
app.include_router(intelligence.router, prefix=settings.API_V1_PREFIX)
app.include_router(camera_lab.router, prefix=settings.API_V1_PREFIX)
app.include_router(learning.router, prefix=settings.API_V1_PREFIX)
app.include_router(announcements.router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Health"])
def health_check() -> JSONResponse:
    """Liveness and database readiness probe."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        logger.error("Health check database probe failed.")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "error", "app": settings.APP_NAME, "env": settings.APP_ENV, "database": "unavailable"},
        )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV, "database": "ok"},
    )
