"""
AEROsense Anomaly Intelligence Router (`/api/v1/anomalies`).
Provides anomaly event logs, statistical breakdowns across methods and severities,
and on-demand anomaly detection execution.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from backend.api.deps import get_auth_service, get_current_user, get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager
from backend.services.anomaly_service import AnomalyService
from backend.services.auth_service import AuthService
from backend.services.runs_service import RunsService

logger = logging.getLogger("aerosense.api.anomalies")
router = APIRouter(prefix="/anomalies", tags=["Anomalies"])


class AnomalyDetectRequest(BaseModel):
    limit_readings: int = 500
    persist: bool = True


@router.get("/events")
def list_anomaly_events(
    sensor_name: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    method: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve recorded anomaly incidents formatted for dashboard presentation."""
    anom_svc = AnomalyService(db_manager=db_mgr)
    df = anom_svc.get_anomalies_dataframe(
        limit=limit,
        sensor_name=sensor_name,
        severity=severity,
        method=method,
    )

    if df.empty:
        return {"events": [], "count": 0}

    # Ensure datetime is formatted cleanly
    if "timestamp" in df.columns:
        df["timestamp"] = df["timestamp"].astype(str)

    records = df.where(df.notna(), None).to_dict(orient="records")
    return {"events": records, "count": len(records)}


@router.get("/summary")
def get_anomaly_summary(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Breakdown of anomaly distributions by detection algorithm, severity, and sensor channel."""
    anom_svc = AnomalyService(db_manager=db_mgr)
    summary = anom_svc.get_anomaly_summary()
    methods = anom_svc.get_method_comparison()
    sensors = anom_svc.get_sensor_breakdown()

    return {
        "summary": summary,
        "by_method": methods,
        "by_sensor": sensors,
    }


@router.post("/detect")
def trigger_anomaly_detection(
    payload: AnomalyDetectRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:alerts")),
) -> Dict[str, Any]:
    """Execute anomaly detection pipeline against recent observations."""
    runs_svc = RunsService(db_mgr)
    anom_svc = AnomalyService(db_manager=db_mgr)

    def _execute():
        with db_mgr.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, timestamp, temperature, humidity, smoke, carbon_monoxide,
                       ammonia, nitrogen_oxides, pm25, source
                FROM sensor_readings
                ORDER BY timestamp DESC
                LIMIT ?;
                """,
                (payload.limit_readings,),
            ).fetchall()
        if not rows:
            return {"detected_count": 0, "rows_affected": 0}

        import pandas as pd
        df = pd.DataFrame.from_records([tuple(r) for r in rows], columns=[d[0] for d in conn.description or []])
        df = df.sort_values("timestamp").reset_index(drop=True)

        detected = anom_svc.detect_anomalies(df, persist=payload.persist)
        return {"detected_count": len(detected), "rows_affected": len(detected)}

    run_id, res = runs_svc.record_quick_run(
        run_type="anomaly_detection",
        fn=_execute,
        triggered_by=current_user["email"],
    )

    auth_service.log_audit(
        actor=current_user["email"],
        action="TRIGGER_ANOMALY_DETECTION",
        resource_type="anomalies",
        resource_id=run_id,
        details=res,
    )
    return {"status": "ok", "run_id": run_id, "summary": res}
