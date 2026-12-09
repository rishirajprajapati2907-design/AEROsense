"""
AEROsense Historical Analytics Router (`/api/v1/analytics`).
Provides descriptive statistics, Pearson/Spearman correlation matrices, OLS linear trends,
and period-over-period comparisons backed by real SQLite historical records.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from backend.analytics.correlation_analysis import compute_correlation_matrix
from backend.analytics.descriptive_analytics import calculate_sensor_descriptives
from backend.analytics.period_comparison import compare_periods
from backend.analytics.trend_analysis import evaluate_linear_trend
from backend.api.deps import get_db_manager
from backend.database.db_connection import DatabaseConnectionManager
from backend.database.sensor_repository import SensorRepository

logger = logging.getLogger("aerosense.api.analytics")
router = APIRouter(prefix="/analytics", tags=["Analytics"])

NUMERIC_SENSORS = [
    "temperature",
    "humidity",
    "smoke",
    "carbon_monoxide",
    "ammonia",
    "nitrogen_oxides",
    "pm25",
]


@router.get("/stats")
def get_descriptive_stats(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Calculate univariate descriptive statistics per sensor channel."""
    repo = SensorRepository(db_mgr)
    if start_date and end_date:
        df = repo.get_readings_by_date_range(start_date, end_date, source=source)
    else:
        df = repo.get_readings_dataframe(source=source)

    if df.empty:
        return {"statistics": {}, "total_records": 0}

    stats = {}
    for col in NUMERIC_SENSORS:
        if col in df.columns:
            res = calculate_sensor_descriptives(df[col], sensor_name=col)
            stats[col] = res.to_dict()

    return {"statistics": stats, "total_records": len(df)}


@router.get("/correlation")
def get_correlation_matrix(
    method: str = Query("pearson", regex="^(pearson|spearman)$"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Compute pairwise Pearson or Spearman correlation matrix across sensor channels."""
    repo = SensorRepository(db_mgr)
    if start_date and end_date:
        df = repo.get_readings_by_date_range(start_date, end_date)
    else:
        df = repo.get_readings_dataframe()

    if df.empty:
        return {"matrix": [], "sensors": [], "method": method}

    res = compute_correlation_matrix(df, method=method, sensor_columns=NUMERIC_SENSORS)
    return res.to_dict()


@router.get("/trends")
def get_trend_analysis(
    sensor: Optional[str] = Query(None, description="Specific sensor to evaluate, or all"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Fit OLS linear regression to evaluate trajectory and rate of change."""
    repo = SensorRepository(db_mgr)
    if start_date and end_date:
        df = repo.get_readings_by_date_range(start_date, end_date)
    else:
        df = repo.get_readings_dataframe()

    if df.empty or "timestamp" not in df.columns:
        return {"trends": {}}

    targets = [sensor.lower()] if sensor and sensor.lower() in NUMERIC_SENSORS else NUMERIC_SENSORS
    trends = {}
    for s_name in targets:
        if s_name in df.columns:
            tr = evaluate_linear_trend(df[s_name], df["timestamp"], sensor_name=s_name)
            trends[s_name] = tr.to_dict()

    return {"trends": trends, "total_records": len(df)}


@router.get("/comparison")
def get_period_comparison(
    days: int = Query(7, ge=1, le=90),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Compare current time period metrics against preceding baseline period."""
    repo = SensorRepository(db_mgr)
    df = repo.get_readings_dataframe()
    if df.empty or "timestamp" not in df.columns:
        return {"comparison": {}}

    import pandas as pd
    df["_dt"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
    df_sorted = df.dropna(subset=["_dt"]).sort_values("_dt")
    if len(df_sorted) < 20:
        return {"comparison": {}}

    latest_dt = df_sorted["_dt"].iloc[-1]
    cutoff_curr = latest_dt - pd.Timedelta(days=days)
    cutoff_prev = cutoff_curr - pd.Timedelta(days=days)

    df_curr = df_sorted[df_sorted["_dt"] >= cutoff_curr]
    df_prev = df_sorted[(df_sorted["_dt"] >= cutoff_prev) & (df_sorted["_dt"] < cutoff_curr)]

    if len(df_curr) < 10 or len(df_prev) < 10:
        # Fallback to chronological partition halves
        half = len(df_sorted) // 2
        df_prev = df_sorted.iloc[:half]
        df_curr = df_sorted.iloc[half:]

    res = compare_periods(df_curr, df_prev, sensor_columns=NUMERIC_SENSORS)
    return res.to_dict()
