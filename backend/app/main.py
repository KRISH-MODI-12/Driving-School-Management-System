"""DriveX FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.redis_client import verify_redis_startup
from app.routers import admin, announcements, auth, bookings, camera_lab, courses, dashboards, driving_analysis, enquiries, finance, instructors, intelligence, learning, progress, rto, students, vehicles, virtual_coach

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    verify_redis_startup()
    yield


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    version="0.1.0",
    description="AI-Powered Driving School Management System",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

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
def health_check() -> dict[str, str]:
    """Liveness and readiness probe."""
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}
