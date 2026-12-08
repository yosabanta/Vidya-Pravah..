"""VidyaPravah FastAPI application entrypoint backed by MongoDB Atlas."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.core.exceptions import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    value_error_handler,
)
from app.db.mongo import mongo_manager
from app.routers import (
    attendance,
    auth,
    complaints,
    dashboards,
    gatepasses,
    help_a_friend,
    materials,
    notices,
    placement,
    users,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Connect and ping MongoDB Atlas on startup; close cleanly on shutdown."""
    mongo_manager.connect()
    try:
        yield
    finally:
        mongo_manager.close()


def create_app() -> FastAPI:
    """Create and configure the VidyaPravah FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="VidyaPravah Campus Operations & Student Readiness Backend API (MongoDB Atlas).",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(ValueError, value_error_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    api_prefix = "/api/v1"

    @app.get(f"{api_prefix}/health", tags=["Health"])
    def health_check() -> JSONResponse:
        """Verify service health and live MongoDB Atlas connectivity via ping."""
        connected = mongo_manager.ping()
        payload = {
            "status": "ok" if connected else "degraded",
            "service": settings.app_name,
            "storage_mode": "mongodb-atlas",
            "database_connected": connected,
            "database_name": settings.mongodb_db_name,
            "environment": settings.app_env,
        }
        code = status.HTTP_200_OK if connected else status.HTTP_503_SERVICE_UNAVAILABLE
        return JSONResponse(status_code=code, content=payload)

    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(users.router, prefix=api_prefix)
    app.include_router(complaints.router, prefix=api_prefix)
    app.include_router(gatepasses.router, prefix=api_prefix)
    app.include_router(placement.router, prefix=api_prefix)
    app.include_router(attendance.router, prefix=api_prefix)
    app.include_router(notices.router, prefix=api_prefix)
    app.include_router(materials.router, prefix=api_prefix)
    app.include_router(help_a_friend.router, prefix=api_prefix)
    app.include_router(dashboards.router, prefix=api_prefix)

    frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
    if frontend_dir.is_dir():
        app.mount("/ui", StaticFiles(directory=str(frontend_dir), html=True), name="frontend-ui")

        @app.get("/", include_in_schema=False)
        def root_redirect() -> RedirectResponse:
            """Redirect bare root URL to the VidyaPravah frontend UI."""
            return RedirectResponse(url="/ui/index.html")

    return app


app = create_app()
