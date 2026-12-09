"""
AEROsense FastAPI Application Entrypoint (Phase 1 Stabilization & Health Core).
Provides structured logging, database migration initialization, CORS configuration,
and unified `/health` + `/api/v1/health` operational readiness endpoints.
"""

from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routers import (
    activity_logs,
    alerts,
    analytics,
    anomalies,
    auth,
    devices,
    integrations,
    maintenance,
    overview,
    predictions,
    reports,
    runs,
    settings,
    team,
    telemetry,
)
from backend.core.logging_config import configure_logging
from backend.database.db_connection import DatabaseConnectionManager, default_db_manager
from backend.database.migrations import run_migrations
from backend.intelligence.prediction.model_manager import ModelManager
from backend.services.aqi_readiness import AQIReadinessService

load_dotenv()
configure_logging(os.environ.get("AEROSENSE_LOG_LEVEL", "INFO"))
logger = logging.getLogger("aerosense.api")


def _parse_cors_origins() -> list[str]:
    raw = os.environ.get(
        "AEROSENSE_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8501",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup schema migrations cleanly without blocking or deleting historical data."""
    db_mgr: DatabaseConnectionManager = getattr(app.state, "db_manager", default_db_manager)
    mig_res = run_migrations(db_mgr)
    logger.info("Database migrations verified: applied_now=%s", mig_res.get("applied_now"))

    scheduler = None
    if os.environ.get("AEROSENSE_ENABLE_SCHEDULER", "0").lower() in ("1", "true", "yes"):
        from backend.scheduler.scheduler import AerosenseScheduler

        scheduler = AerosenseScheduler(db_mgr)
        scheduler.start()
        app.state.scheduler = scheduler

    yield

    if scheduler:
        scheduler.shutdown()


def create_app(db_manager: DatabaseConnectionManager | None = None) -> FastAPI:
    """Factory creating the AEROsense FastAPI application."""
    app = FastAPI(
        title="AEROsense Environmental Intelligence API",
        version="2.0.0-phase1",
        lifespan=lifespan,
    )
    app.state.db_manager = db_manager or default_db_manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_parse_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _build_health_payload() -> Dict[str, Any]:
        t0 = time.perf_counter()
        db_mgr: DatabaseConnectionManager = app.state.db_manager
        with db_mgr.get_connection() as conn:
            row_counts: Dict[str, int] = {}
            for tbl in (
                "sensor_readings",
                "anomaly_logs",
                "prediction_logs",
                "devices",
                "notifications",
                "runs",
                "alert_rules",
                "alert_events",
            ):
                exists = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?;",
                    (tbl,),
                ).fetchone()
                if exists:
                    row_counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl};").fetchone()[0])

            latest_row = None
            if "sensor_readings" in row_counts:
                latest_row = conn.execute(
                    "SELECT timestamp, source FROM sensor_readings ORDER BY timestamp DESC LIMIT 1;"
                ).fetchone()
            mig_count = 0
            if conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations';"
            ).fetchone():
                mig_count = int(conn.execute("SELECT COUNT(*) FROM schema_migrations;").fetchone()[0])

        db_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        saved_models = ModelManager().list_saved_models()
        aqi_status = AQIReadinessService(db_mgr).evaluate()

        return {
            "status": "ok",
            "service": "aerosense-api",
            "version": app.version,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "database": {
                "path": os.path.basename(db_mgr.db_path) if db_mgr.db_path != ":memory:" else ":memory:",
                "latency_ms": db_latency_ms,
                "migrations_applied": mig_count,
                "row_counts": row_counts,
                "latest_reading_timestamp": latest_row["timestamp"] if latest_row else None,
                "latest_reading_source": latest_row["source"] if latest_row else None,
            },
            "models": {
                "saved_artifacts_count": len(saved_models),
                "sensors_covered": sorted({m.get("sensor_name", "") for m in saved_models if m.get("sensor_name")}),
            },
            "aqi_readiness": {
                "ready": aqi_status["ready"],
                "passed_count": aqi_status["passed_count"],
                "total_checks": aqi_status["total_checks"],
            },
        }

    @app.get("/health")
    def health_check() -> Dict[str, Any]:
        return _build_health_payload()

    @app.get("/api/v1/health")
    def api_v1_health_check() -> Dict[str, Any]:
        return _build_health_payload()

    # Mount all domain routers under /api/v1
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(overview.router, prefix="/api/v1")
    app.include_router(devices.router, prefix="/api/v1")
    app.include_router(telemetry.router, prefix="/api/v1")
    app.include_router(analytics.router, prefix="/api/v1")
    app.include_router(predictions.router, prefix="/api/v1")
    app.include_router(anomalies.router, prefix="/api/v1")
    app.include_router(alerts.router, prefix="/api/v1")
    app.include_router(maintenance.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")
    app.include_router(team.router, prefix="/api/v1")
    app.include_router(integrations.router, prefix="/api/v1")
    app.include_router(activity_logs.router, prefix="/api/v1")
    app.include_router(runs.router, prefix="/api/v1")
    app.include_router(settings.router, prefix="/api/v1")

    # Static assets and SPA serving (when frontend build is present)
    frontend_dist = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "frontend",
        "dist",
    )
    assets_dir = os.path.join(frontend_dist, "assets")
    if os.path.isdir(assets_dir):
        from fastapi.staticfiles import StaticFiles

        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    from starlette.responses import FileResponse, Response

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path in ("health", "docs", "openapi.json", "redoc"):
            return Response(status_code=404)
        if os.path.isdir(frontend_dist):
            candidate = os.path.join(frontend_dist, full_path)
            if full_path and os.path.isfile(candidate):
                return FileResponse(candidate)
            index_file = os.path.join(frontend_dist, "index.html")
            if os.path.isfile(index_file):
                return FileResponse(index_file)
        return Response(
            content="AEROsense API running. Run 'npm run build' inside frontend/ to build the dashboard UI.",
            media_type="text/plain",
        )

    return app



app = create_app()
