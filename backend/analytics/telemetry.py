"""
AEROsense Real-Time Telemetry & Historical Series Router (`/api/v1/telemetry`).
Serves verified sensor measurements with hardware-faithful ADC units and downsampling.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from backend.api.deps import get_db_manager
from backend.database.db_connection import DatabaseConnectionManager
from backend.database.sensor_repository import SensorRepository
from thingspeak_client import format_elapsed_time

logger = logging.getLogger("aerosense.api.telemetry")
router = APIRouter(prefix="/telemetry", tags=["Telemetry"])


@router.get("/latest")
def get_latest_telemetry(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve the latest verified sensor telemetry entry with hardware status."""
    now_utc = datetime.now(timezone.utc)
    repo = SensorRepository(db_mgr)

    with db_mgr.get_connection() as conn:
        row = conn.execute(
            "SELECT id, timestamp, temperature, humidity, smoke, carbon_monoxide, "
            "ammonia, nitrogen_oxides, pm25, source, entry_id, device_id "
            "FROM sensor_readings ORDER BY timestamp DESC LIMIT 1;"
        ).fetchone()

        mappings = {
            r["sensor_key"]: dict(r)
            for r in conn.execute("SELECT * FROM field_mapping;").fetchall()
        }

    if not row:
        return {
            "status": "empty",
            "message": "No telemetry readings found.",
            "reading": None,
        }

    # Calculate status and elapsed time
    seconds_since = None
    try:
        clean_ts = str(row["timestamp"]).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean_ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        seconds_since = max(0.0, (now_utc - dt).total_seconds())
    except Exception:
        pass

    state = "LIVE" if seconds_since and seconds_since < 300.0 else ("STALE" if seconds_since and seconds_since < 900.0 else "OFFLINE")

    channels = {
        "temperature": {
            "field": "field1",
            "name": "Temperature",
            "value": row["temperature"],
            "unit": "°C",
            "is_calibrated": True,
        },
        "humidity": {
            "field": "field2",
            "name": "Relative Humidity",
            "value": row["humidity"],
            "unit": "%",
            "is_calibrated": True,
        },
        "smoke": {
            "field": "field3",
            "name": "Smoke",
            "value": row["smoke"],
            "unit": mappings.get("smoke", {}).get("unit", "ADC"),
            "is_calibrated": bool(mappings.get("smoke", {}).get("is_calibrated", 0)),
        },
        "carbon_monoxide": {
            "field": "field4",
            "name": "Carbon Monoxide",
            "value": row["carbon_monoxide"],
            "unit": mappings.get("carbon_monoxide", {}).get("unit", "ADC"),
            "is_calibrated": bool(mappings.get("carbon_monoxide", {}).get("is_calibrated", 0)),
        },
        "ammonia": {
            "field": "field5",
            "name": "Ammonia",
            "value": row["ammonia"],
            "unit": mappings.get("ammonia", {}).get("unit", "ADC"),
            "is_calibrated": bool(mappings.get("ammonia", {}).get("is_calibrated", 0)),
        },
        "nitrogen_oxides": {
            "field": "field6",
            "name": "Nitrogen Oxides",
            "value": row["nitrogen_oxides"],
            "unit": mappings.get("nitrogen_oxides", {}).get("unit", "ADC"),
            "is_calibrated": bool(mappings.get("nitrogen_oxides", {}).get("is_calibrated", 0)),
        },
        "pm25": {
            "field": "field7",
            "name": "Particulate Matter PM2.5",
            "value": row["pm25"],
            "unit": mappings.get("pm25", {}).get("unit", "ADC"),
            "is_calibrated": bool(mappings.get("pm25", {}).get("is_calibrated", 0)),
        },
    }

    return {
        "id": row["id"],
        "timestamp": row["timestamp"],
        "device_id": row["device_id"] or "ESP32-AEROSENSE-MAIN",
        "source": row["source"],
        "status": state,
        "seconds_since_last": seconds_since,
        "time_elapsed_display": format_elapsed_time(seconds_since),
        "channels": channels,
    }


@router.get("/history")
def get_telemetry_history(
    start_date: Optional[str] = Query(None, description="ISO timestamp start filter"),
    end_date: Optional[str] = Query(None, description="ISO timestamp end filter"),
    source: Optional[str] = Query(None, description="Source filter (e.g. thingspeak_live, historical_excel)"),
    interval: str = Query("auto", description="Aggregation bucket: auto, 1m, 5m, 15m, 1h, 1d"),
    max_points: int = Query(600, description="Max data points to return for responsive charting"),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve downsampled historical telemetry for charts with exact units."""
    repo = SensorRepository(db_mgr)
    df = repo.get_downsampled_readings(
        start_date=start_date,
        end_date=end_date,
        source=source,
        interval=interval,
        max_points=min(max(10, max_points), 2000),
    )

    if df.empty:
        return {"data": [], "points": 0, "units": {}}

    # Convert timestamps to ISO string
    if "timestamp" in df.columns:
        df["timestamp"] = df["timestamp"].astype(str)

    # Clean NaN values to None for valid JSON serialization
    records = df.where(df.notna(), None).to_dict(orient="records")

    with db_mgr.get_connection() as conn:
        mappings = {
            r["sensor_key"]: r["unit"]
            for r in conn.execute("SELECT sensor_key, unit FROM field_mapping;").fetchall()
        }

    units = {
        "temperature": "°C",
        "humidity": "%",
        "smoke": mappings.get("smoke", "ADC"),
        "carbon_monoxide": mappings.get("carbon_monoxide", "ADC"),
        "ammonia": mappings.get("ammonia", "ADC"),
        "nitrogen_oxides": mappings.get("nitrogen_oxides", "ADC"),
        "pm25": mappings.get("pm25", "ADC"),
    }

    return {
        "data": records,
        "points": len(records),
        "units": units,
        "interval_used": interval,
    }


@router.get("/channels")
def get_channel_metadata(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """List sensor channels with hardware models and calibration metadata."""
    with db_mgr.get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM field_mapping ORDER BY field_key ASC;"
        ).fetchall()
        channels = [dict(r) for r in rows]

    return {"channels": channels, "total": len(channels)}
