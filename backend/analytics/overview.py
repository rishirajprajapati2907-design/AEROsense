"""
AEROsense Overview Dashboard Router (`/api/v1/overview`).
Aggregates enterprise KPI metrics, device health status, latest reading with verified units,
anomaly counts, active alerts, and strict AQI readiness gate status.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends

from backend.api.deps import get_db_manager
from backend.database.db_connection import DatabaseConnectionManager
from backend.services.aqi_readiness import AQIReadinessService
from thingspeak_client import format_elapsed_time

logger = logging.getLogger("aerosense.api.overview")
router = APIRouter(prefix="/overview", tags=["Overview"])


@router.get("/kpi")
def get_overview_kpis(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve consolidated overview KPIs backed by SQLite tables."""
    now_utc = datetime.now(timezone.utc)

    with db_mgr.get_connection() as conn:
        # Total readings count
        total_readings = int(conn.execute("SELECT COUNT(*) FROM sensor_readings;").fetchone()[0])

        # Latest sensor reading
        latest_row = conn.execute(
            "SELECT id, timestamp, temperature, humidity, smoke, carbon_monoxide, "
            "ammonia, nitrogen_oxides, pm25, source, entry_id, device_id "
            "FROM sensor_readings ORDER BY timestamp DESC LIMIT 1;"
        ).fetchone()

        # Anomaly count past 24 hours
        yesterday_iso = (now_utc - timedelta(hours=24)).isoformat()
        anomalies_24h = int(
            conn.execute(
                "SELECT COUNT(*) FROM anomaly_logs WHERE timestamp >= ?;",
                (yesterday_iso,),
            ).fetchone()[0]
        )
        total_anomalies = int(conn.execute("SELECT COUNT(*) FROM anomaly_logs;").fetchone()[0])

        # Open alerts count
        open_alerts = int(
            conn.execute(
                "SELECT COUNT(*) FROM alert_events WHERE status = 'OPEN';"
            ).fetchone()[0]
        )
        total_rules = int(conn.execute("SELECT COUNT(*) FROM alert_rules;").fetchone()[0])

        # Device state
        device_row = conn.execute(
            "SELECT device_id, device_name, status, last_seen, last_successful_upload "
            "FROM devices LIMIT 1;"
        ).fetchone()

    # Calculate data freshness and distinct states
    latest_reading: Optional[Dict[str, Any]] = None
    seconds_since_last: Optional[float] = None
    hardware_state = "OFFLINE"
    freshness_label = "No telemetry"

    if latest_row:
        raw_ts = latest_row["timestamp"]
        try:
            ts_clean = str(raw_ts).strip().replace("Z", "+00:00")
            dt = datetime.fromisoformat(ts_clean)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            seconds_since_last = max(0.0, (now_utc - dt).total_seconds())
            freshness_label = format_elapsed_time(seconds_since_last)

            # Strict 3-state hardware status
            if seconds_since_last < 300.0:
                hardware_state = "LIVE"
            elif seconds_since_last < 900.0:
                hardware_state = "STALE"
            else:
                hardware_state = "OFFLINE"
        except Exception:
            freshness_label = "Unknown"

        latest_reading = {
            "id": latest_row["id"],
            "timestamp": latest_row["timestamp"],
            "device_id": latest_row["device_id"] or "ESP32-AEROSENSE-MAIN",
            "source": latest_row["source"],
            "metrics": {
                "temperature": {
                    "label": "Temperature",
                    "value": latest_row["temperature"],
                    "unit": "°C",
                    "type": "physical",
                },
                "humidity": {
                    "label": "Relative Humidity",
                    "value": latest_row["humidity"],
                    "unit": "%",
                    "type": "physical",
                },
                "smoke": {
                    "label": "Smoke Raw",
                    "value": latest_row["smoke"],
                    "unit": "ADC",
                    "type": "raw_adc",
                },
                "carbon_monoxide": {
                    "label": "Carbon Monoxide Raw",
                    "value": latest_row["carbon_monoxide"],
                    "unit": "ADC",
                    "type": "raw_adc",
                },
                "ammonia": {
                    "label": "Ammonia Raw",
                    "value": latest_row["ammonia"],
                    "unit": "ADC",
                    "type": "raw_adc",
                },
                "nitrogen_oxides": {
                    "label": "Nitrogen Oxides Raw",
                    "value": latest_row["nitrogen_oxides"],
                    "unit": "ADC",
                    "type": "raw_adc",
                },
                "pm25": {
                    "label": "Particulate Matter PM2.5 Raw",
                    "value": latest_row["pm25"],
                    "unit": "ADC",
                    "type": "raw_adc",
                },
            },
        }

    # AQI scientific readiness
    aqi_eval = AQIReadinessService(db_mgr).evaluate()

    return {
        "timestamp": now_utc.isoformat(),
        "device": {
            "device_id": device_row["device_id"] if device_row else "ESP32-AEROSENSE-MAIN",
            "device_name": device_row["device_name"] if device_row else "AEROsense Node 01",
            "state": hardware_state,
            "status_color": "#10B981" if hardware_state == "LIVE" else ("#F59E0B" if hardware_state == "STALE" else "#EF4444"),
            "seconds_since_last": seconds_since_last,
            "freshness": freshness_label,
            "api_connectivity": "CONNECTED",
        },
        "metrics_summary": {
            "total_readings": total_readings,
            "anomalies_24h": anomalies_24h,
            "total_anomalies": total_anomalies,
            "open_alerts": open_alerts,
            "configured_rules": total_rules,
        },
        "latest_reading": latest_reading,
        "aqi_gate": {
            "is_enabled": aqi_eval["ready"],
            "status_message": aqi_eval["message"],
            "passed_checks": aqi_eval["passed_count"],
            "total_checks": aqi_eval["total_checks"],
            "checks": aqi_eval["checks"],
        },
    }


@router.get("/recent-readings")
def get_recent_readings(
    limit: int = 20,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve recent sensor readings formatted with exact units."""
    capped_limit = min(max(1, limit), 100)
    with db_mgr.get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, timestamp, temperature, humidity, smoke, carbon_monoxide,
                   ammonia, nitrogen_oxides, pm25, source, entry_id
            FROM sensor_readings
            ORDER BY timestamp DESC
            LIMIT ?;
            """,
            (capped_limit,),
        ).fetchall()
        readings = [dict(r) for r in rows]

    return {
        "readings": readings,
        "units": {
            "temperature": "°C",
            "humidity": "%",
            "smoke": "ADC",
            "carbon_monoxide": "ADC",
            "ammonia": "ADC",
            "nitrogen_oxides": "ADC",
            "pm25": "ADC",
        },
        "count": len(readings),
    }
