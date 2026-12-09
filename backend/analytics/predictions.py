"""
AEROsense AI Intelligence & Forecast Router (`/api/v1/predictions`).
Provides multi-model forecasting (Linear Regression, Random Forest, ARIMA),
model performance leaderboard, and prediction logs.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from backend.api.deps import get_auth_service, get_current_user, get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager
from backend.services.auth_service import AuthService
from backend.services.prediction_service import PredictionService, SUPPORTED_SENSORS
from backend.services.runs_service import RunsService

logger = logging.getLogger("aerosense.api.predictions")
router = APIRouter(prefix="/predictions", tags=["Predictions & AI"])


class ForecastRequest(BaseModel):
    sensor_name: str
    horizon: str = "1h"
    model_type: Optional[str] = None
    persist: bool = True


@router.get("/models")
def get_models_overview(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve preloaded model artifacts and competitive evaluation leaderboard."""
    pred_svc = PredictionService(db_manager=db_mgr)
    summary = pred_svc.preload_saved_models()

    evaluations: Dict[str, Any] = {}
    for s in SUPPORTED_SENSORS:
        eval_res = pred_svc.train_and_evaluate_sensor_models(s, force_retrain=False)
        if eval_res and eval_res.get("success"):
            evaluations[s] = {
                "best_model": eval_res.get("best_model"),
                "metrics": eval_res.get("best_metrics"),
                "sample_count": eval_res.get("train_samples", 0),
                "all_evaluations": eval_res.get("model_evaluations"),
            }

    return {
        "supported_sensors": SUPPORTED_SENSORS,
        "preloaded_count": summary.get("count", 0),
        "best_models": summary.get("best_models", {}),
        "evaluations": evaluations,
    }


@router.post("/forecast")
def generate_forecast(
    payload: ForecastRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Generate multi-step future sensor forecasts with confidence interval bounds."""
    sensor_clean = payload.sensor_name.lower().strip()
    if sensor_clean not in SUPPORTED_SENSORS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported sensor '{payload.sensor_name}'. Supported: {SUPPORTED_SENSORS}",
        )

    valid_horizons = ("15m", "30m", "1h", "6h")
    if payload.horizon.lower() not in valid_horizons:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid horizon '{payload.horizon}'. Supported: {valid_horizons}",
        )

    pred_svc = PredictionService(db_manager=db_mgr)
    forecast = pred_svc.generate_forecast(
        sensor_name=sensor_clean,
        horizon=payload.horizon.lower(),
        model_type=payload.model_type,
        persist=payload.persist,
    )

    if not forecast.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=forecast.get("error", "Forecast generation failed."),
        )

    return forecast


@router.get("/logs")
def get_prediction_logs(
    sensor_name: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Fetch recent prediction logs recorded in SQLite."""
    pred_svc = PredictionService(db_manager=db_mgr)
    df = pred_svc.get_recent_predictions_df(sensor_name=sensor_name, limit=limit)
    if df.empty:
        return {"logs": [], "count": 0}

    records = df.where(df.notna(), None).to_dict(orient="records")
    return {"logs": records, "count": len(records)}


@router.post("/train")
def train_sensor_models(
    sensor_name: str = Query("temperature"),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:models")),
) -> Dict[str, Any]:
    """Retrain and evaluate models against current dataset (records a job in `runs`)."""
    sensor_clean = sensor_name.lower().strip()
    if sensor_clean not in SUPPORTED_SENSORS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported sensor '{sensor_name}'.")

    runs_svc = RunsService(db_mgr)
    pred_svc = PredictionService(db_manager=db_mgr)

    run_id, res = runs_svc.record_quick_run(
        run_type="model_training",
        fn=lambda: pred_svc.train_and_evaluate_sensor_models(sensor_clean, force_retrain=True),
        triggered_by=current_user["email"],
    )

    auth_service.log_audit(
        actor=current_user["email"],
        action="TRAIN_MODEL",
        resource_type="models",
        resource_id=sensor_clean,
        details={"run_id": run_id, "best_model": res.get("best_model")},
    )

    return {"status": "ok", "run_id": run_id, "result": res}
