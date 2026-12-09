"""
AEROsense Third-Party & Cloud Integrations Router (`/api/v1/integrations`).
Coordinates ThingSpeak channel polling, connectivity testing, and sync triggers.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from backend.api.deps import get_auth_service, get_current_user, get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager
from backend.database.models import SensorReading
from backend.database.sensor_repository import SensorRepository
from backend.services.auth_service import AuthService
from backend.services.runs_service import RunsService
from thingspeak_client import ThingSpeakClient

logger = logging.getLogger("aerosense.api.integrations")
router = APIRouter(prefix="/integrations", tags=["Integrations"])


class ThingSpeakUpdateRequest(BaseModel):
    channel_id: Optional[int] = None
    read_api_key: Optional[str] = None
    sync_interval_seconds: Optional[int] = None


@router.get("/thingspeak")
def get_thingspeak_status(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve ThingSpeak cloud integration status, credentials, and telemetry latency."""
    channel_id = int(os.environ.get("THINGSPEAK_CHANNEL_ID", "3540991"))
    has_api_key = bool(os.environ.get("THINGSPEAK_READ_API_KEY", "").strip())
    masked_key = (
        f"{os.environ.get('THINGSPEAK_READ_API_KEY', '')[:3]}***"
        if has_api_key
        else "NOT_SET"
    )

    client = ThingSpeakClient(channel_id=channel_id)
    entry, status_info = client.fetch_latest()

    with db_mgr.get_connection() as conn:
        latest_live_row = conn.execute(
            "SELECT timestamp, entry_id FROM sensor_readings WHERE source = 'thingspeak_live' "
            "ORDER BY timestamp DESC LIMIT 1;"
        ).fetchone()

    return {
        "channel_id": channel_id,
        "read_api_key_configured": has_api_key,
        "read_api_key_masked": masked_key,
        "api_connected": status_info.api_connected,
        "channel_state": status_info.state,
        "status_label": status_info.status_label,
        "status_color": status_info.status_color,
        "latency_ms": client.last_latency_ms,
        "last_entry_time": status_info.last_entry_time.isoformat() if status_info.last_entry_time else None,
        "time_elapsed_display": status_info.time_elapsed_display,
        "error_message": status_info.error_message,
        "latest_synced_entry_id": latest_live_row["entry_id"] if latest_live_row else None,
        "latest_synced_timestamp": latest_live_row["timestamp"] if latest_live_row else None,
    }


@router.post("/thingspeak/sync")
def trigger_thingspeak_sync(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("write:telemetry")),
) -> Dict[str, Any]:
    """Manually invoke a ThingSpeak sync cycle and record execution in `runs`."""
    runs_svc = RunsService(db_mgr)
    repo = SensorRepository(db_mgr)
    channel_id = int(os.environ.get("THINGSPEAK_CHANNEL_ID", "3540991"))
    client = ThingSpeakClient(channel_id=channel_id)

    def _sync():
        entry, status_info = client.fetch_latest(use_cache=False)
        if not entry:
            return {
                "success": False,
                "status": status_info.state,
                "message": status_info.error_message or "No telemetry entry returned.",
                "rows_affected": 0,
            }

        # Check duplicate
        is_dup = repo.check_duplicate(
            source="thingspeak_live",
            entry_id=str(entry.entry_id) if entry.entry_id else None,
            timestamp=entry.timestamp.isoformat(),
        )
        if is_dup:
            return {
                "success": True,
                "status": "UP_TO_DATE",
                "message": f"Entry #{entry.entry_id} already exists in database.",
                "rows_affected": 0,
            }

        # Insert new reading
        record = SensorReading(
            timestamp=entry.timestamp.isoformat(),
            temperature=entry.values.get("field1"),
            humidity=entry.values.get("field2"),
            smoke=entry.values.get("field3"),
            carbon_monoxide=entry.values.get("field4"),
            ammonia=entry.values.get("field5"),
            nitrogen_oxides=entry.values.get("field6"),
            pm25=entry.values.get("field7"),
            source="thingspeak_live",
            entry_id=str(entry.entry_id) if entry.entry_id else None,
            device_id="ESP32-AEROSENSE-MAIN",
        )
        ins_res = repo.bulk_insert_readings([record])
        inserted = ins_res[0] if isinstance(ins_res, tuple) else int(ins_res)

        # Also update device last_seen
        with db_mgr.transaction() as conn:
            conn.execute(
                """
                UPDATE devices
                SET last_seen = ?, last_successful_upload = ?, status = 'LIVE',
                    total_packets_sent = total_packets_sent + ?
                WHERE device_id = 'ESP32-AEROSENSE-MAIN';
                """,
                (entry.timestamp.isoformat(), entry.timestamp.isoformat(), inserted),
            )

        return {
            "success": True,
            "status": "INSERTED",
            "entry_id": entry.entry_id,
            "rows_affected": inserted,
        }

    run_id, summary = runs_svc.record_quick_run(
        run_type="telemetry_sync",
        fn=_sync,
        triggered_by=current_user["email"],
    )

    auth_service.log_audit(
        actor=current_user["email"],
        action="TRIGGER_SYNC",
        resource_type="integrations",
        resource_id=run_id,
        details=summary,
    )
    return {"status": "ok", "run_id": run_id, "summary": summary}
