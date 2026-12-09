"""
AEROsense IoT Devices Management Router (`/api/v1/devices`).
Provides registration, health tracking, sensor inventory, and 3-state hardware status.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.api.deps import get_auth_service, get_current_user, get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager
from backend.services.auth_service import AuthService
from thingspeak_client import format_elapsed_time

logger = logging.getLogger("aerosense.api.devices")
router = APIRouter(prefix="/devices", tags=["Devices"])


class DeviceCreateRequest(BaseModel):
    device_id: str
    device_name: str
    device_type: str = "ESP32"
    firmware_version: str = "1.0.0"
    mac_address: Optional[str] = None
    ip_address: Optional[str] = None
    channel_id: Optional[int] = 3540991
    stale_threshold_seconds: int = 900
    offline_threshold_seconds: int = 3600


class DeviceUpdateRequest(BaseModel):
    device_name: Optional[str] = None
    firmware_version: Optional[str] = None
    ip_address: Optional[str] = None
    stale_threshold_seconds: Optional[int] = None
    offline_threshold_seconds: Optional[int] = None


@router.get("")
def list_devices(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """List all registered devices with computed real-time transmission health."""
    now_utc = datetime.now(timezone.utc)

    with db_mgr.get_connection() as conn:
        devices = [dict(r) for r in conn.execute("SELECT * FROM devices ORDER BY device_id ASC;").fetchall()]

        # Query latest reading timestamp
        latest_row = conn.execute(
            "SELECT timestamp FROM sensor_readings ORDER BY timestamp DESC LIMIT 1;"
        ).fetchone()

    latest_ts_str = latest_row["timestamp"] if latest_row else None
    seconds_since_telemetry = None
    if latest_ts_str:
        try:
            clean_ts = str(latest_ts_str).strip().replace("Z", "+00:00")
            dt = datetime.fromisoformat(clean_ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            seconds_since_telemetry = max(0.0, (now_utc - dt).total_seconds())
        except Exception:
            pass

    for dev in devices:
        # Evaluate transmission status
        stale_limit = dev.get("stale_threshold_seconds") or 300
        offline_limit = dev.get("offline_threshold_seconds") or 900

        if seconds_since_telemetry is None:
            dev["state"] = "OFFLINE"
            dev["freshness_label"] = "No data"
        elif seconds_since_telemetry < stale_limit:
            dev["state"] = "LIVE"
            dev["freshness_label"] = format_elapsed_time(seconds_since_telemetry)
        elif seconds_since_telemetry < offline_limit:
            dev["state"] = "STALE"
            dev["freshness_label"] = format_elapsed_time(seconds_since_telemetry)
        else:
            dev["state"] = "OFFLINE"
            dev["freshness_label"] = format_elapsed_time(seconds_since_telemetry)

        dev["api_link_status"] = "CONNECTED"
        dev["hardware_status"] = dev["state"]
        dev["seconds_since_last"] = seconds_since_telemetry

    return {"devices": devices, "total": len(devices)}


@router.get("/{device_id}")
def get_device_detail(
    device_id: str,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve detailed telemetry and sensor catalog for a specific device."""
    with db_mgr.get_connection() as conn:
        row = conn.execute("SELECT * FROM devices WHERE device_id = ? LIMIT 1;", (device_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found.")
        dev = dict(row)

        mappings = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM field_mapping WHERE device_id = ? ORDER BY field_key ASC;",
                (device_id,),
            ).fetchall()
        ]
        calibrations = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM calibration_records WHERE device_id = ? ORDER BY calibrated_at DESC;",
                (device_id,),
            ).fetchall()
        ]

    dev["sensors"] = mappings
    dev["calibration_history"] = calibrations
    return dev


@router.post("", status_code=status.HTTP_201_CREATED)
def register_device(
    payload: DeviceCreateRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:devices")),
) -> Dict[str, Any]:
    """Register a new IoT node into AEROsense."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_mgr.get_connection() as conn:
        existing = conn.execute("SELECT 1 FROM devices WHERE device_id = ?;", (payload.device_id,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Device '{payload.device_id}' already registered.",
            )

    with db_mgr.transaction() as conn:
        conn.execute(
            """
            INSERT INTO devices (
                device_id, device_name, device_type, firmware_version, mac_address,
                ip_address, channel_id, status, stale_threshold_seconds,
                offline_threshold_seconds, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'OFFLINE', ?, ?, ?, ?);
            """,
            (
                payload.device_id,
                payload.device_name,
                payload.device_type,
                payload.firmware_version,
                payload.mac_address,
                payload.ip_address,
                payload.channel_id,
                payload.stale_threshold_seconds,
                payload.offline_threshold_seconds,
                now_iso,
                now_iso,
            ),
        )

    auth_service.log_audit(
        actor=current_user["email"],
        action="REGISTER_DEVICE",
        resource_type="devices",
        resource_id=payload.device_id,
        details=payload.dict(),
    )
    return {"status": "ok", "device_id": payload.device_id}


@router.put("/{device_id}")
def update_device(
    device_id: str,
    payload: DeviceUpdateRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:devices")),
) -> Dict[str, Any]:
    """Update configuration properties for an existing device."""
    fields = []
    params = []
    if payload.device_name is not None:
        fields.append("device_name = ?")
        params.append(payload.device_name)
    if payload.firmware_version is not None:
        fields.append("firmware_version = ?")
        params.append(payload.firmware_version)
    if payload.ip_address is not None:
        fields.append("ip_address = ?")
        params.append(payload.ip_address)
    if payload.stale_threshold_seconds is not None:
        fields.append("stale_threshold_seconds = ?")
        params.append(payload.stale_threshold_seconds)
    if payload.offline_threshold_seconds is not None:
        fields.append("offline_threshold_seconds = ?")
        params.append(payload.offline_threshold_seconds)

    if not fields:
        return {"status": "noop"}

    now_iso = datetime.now(timezone.utc).isoformat()
    fields.append("updated_at = ?")
    params.append(now_iso)
    params.append(device_id)

    with db_mgr.transaction() as conn:
        cursor = conn.execute(f"UPDATE devices SET {', '.join(fields)} WHERE device_id = ?;", params)
        if cursor.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found.")

    auth_service.log_audit(
        actor=current_user["email"],
        action="UPDATE_DEVICE",
        resource_type="devices",
        resource_id=device_id,
        details=payload.dict(exclude_none=True),
    )
    return {"status": "ok", "device_id": device_id}
