"""
AEROsense Hardware Maintenance & Sensor Calibration Router (`/api/v1/maintenance`).
Provides maintenance task management, calibration certificates, and sensor alignment.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from backend.api.deps import get_auth_service, get_current_user, get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager
from backend.services.auth_service import AuthService

logger = logging.getLogger("aerosense.api.maintenance")
router = APIRouter(prefix="/maintenance", tags=["Maintenance & Calibration"])


class MaintenanceTaskCreateRequest(BaseModel):
    title: str
    description: Optional[str] = None
    device_id: str = "ESP32-AEROSENSE-MAIN"
    sensor_key: Optional[str] = None
    task_type: str = "CALIBRATION"
    priority: str = "MEDIUM"
    due_date: Optional[str] = None
    assigned_to: Optional[str] = None


class MaintenanceTaskUpdateRequest(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_to: Optional[str] = None
    description: Optional[str] = None


class CalibrationRecordCreateRequest(BaseModel):
    sensor_key: str
    field_key: Optional[str] = None
    device_id: str = "ESP32-AEROSENSE-MAIN"
    method: str
    reference_instrument: str
    calibrated_unit: str
    slope: float
    intercept: float
    calibrated_at: Optional[str] = None
    valid_until: Optional[str] = None
    is_verified: bool = True
    notes: Optional[str] = None


@router.get("/tasks")
def list_maintenance_tasks(
    status: Optional[str] = Query(None),
    device_id: Optional[str] = Query(None),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """List maintenance and calibration service tasks."""
    clauses = []
    params: List[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status.upper())
    if device_id:
        clauses.append("device_id = ?")
        params.append(device_id)

    where_sql = f"WHERE {' AND '.join(clauses)} " if clauses else ""
    sql = f"SELECT * FROM maintenance_tasks {where_sql}ORDER BY due_date ASC, id DESC;"

    with db_mgr.get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        tasks = [dict(r) for r in rows]

    return {"tasks": tasks, "total": len(tasks)}


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_maintenance_task(
    payload: MaintenanceTaskCreateRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:devices")),
) -> Dict[str, Any]:
    """Create a new maintenance or sensor inspection task."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_mgr.transaction() as conn:
        cursor = conn.execute(
            """
            INSERT INTO maintenance_tasks (
                device_id, sensor_key, title, description, task_type,
                priority, status, due_date, assigned_to, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, ?, ?);
            """,
            (
                payload.device_id,
                payload.sensor_key,
                payload.title,
                payload.description,
                payload.task_type.upper(),
                payload.priority.upper(),
                payload.due_date,
                payload.assigned_to,
                now_iso,
                now_iso,
            ),
        )
        task_id = cursor.lastrowid

    auth_service.log_audit(
        actor=current_user["email"],
        action="CREATE_MAINTENANCE_TASK",
        resource_type="maintenance_tasks",
        resource_id=str(task_id),
        details=payload.dict(),
    )
    return {"status": "ok", "task_id": task_id}


@router.put("/tasks/{task_id}")
def update_maintenance_task(
    task_id: int,
    payload: MaintenanceTaskUpdateRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:devices")),
) -> Dict[str, Any]:
    """Update maintenance task status or assignment."""
    fields = []
    params = []
    now_iso = datetime.now(timezone.utc).isoformat()

    if payload.status is not None:
        fields.append("status = ?")
        params.append(payload.status.upper())
        if payload.status.upper() == "COMPLETED":
            fields.append("completed_at = ?")
            params.append(now_iso)
    if payload.priority is not None:
        fields.append("priority = ?")
        params.append(payload.priority.upper())
    if payload.assigned_to is not None:
        fields.append("assigned_to = ?")
        params.append(payload.assigned_to)
    if payload.description is not None:
        fields.append("description = ?")
        params.append(payload.description)

    if not fields:
        return {"status": "noop"}

    fields.append("updated_at = ?")
    params.append(now_iso)
    params.append(task_id)

    with db_mgr.transaction() as conn:
        cursor = conn.execute(f"UPDATE maintenance_tasks SET {', '.join(fields)} WHERE id = ?;", params)
        if cursor.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")

    auth_service.log_audit(
        actor=current_user["email"],
        action="UPDATE_MAINTENANCE_TASK",
        resource_type="maintenance_tasks",
        resource_id=str(task_id),
        details=payload.dict(exclude_none=True),
    )
    return {"status": "ok", "task_id": task_id}


@router.get("/calibration")
def list_calibration_records(
    sensor_key: Optional[str] = Query(None),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """List historical calibration records and sensor certificates."""
    sql = "SELECT * FROM calibration_records "
    params: List[Any] = []
    if sensor_key:
        sql += "WHERE sensor_key = ? "
        params.append(sensor_key)
    sql += "ORDER BY calibrated_at DESC;"

    with db_mgr.get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        records = [dict(r) for r in rows]

    return {"records": records, "total": len(records)}


@router.post("/calibration", status_code=status.HTTP_201_CREATED)
def register_calibration_record(
    payload: CalibrationRecordCreateRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:settings")),
) -> Dict[str, Any]:
    """
    Register a verified sensor co-location calibration record.
    When verified, atomically updates field_mapping to calibrated physical units.
    """
    cal_date = payload.calibrated_at or datetime.now(timezone.utc).isoformat()
    with db_mgr.transaction() as conn:
        cursor = conn.execute(
            """
            INSERT INTO calibration_records (
                device_id, sensor_key, field_key, method, reference_instrument,
                calibrated_unit, slope, intercept, calibrated_at, valid_until,
                is_verified, notes, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                payload.device_id,
                payload.sensor_key,
                payload.field_key,
                payload.method,
                payload.reference_instrument,
                payload.calibrated_unit,
                payload.slope,
                payload.intercept,
                cal_date,
                payload.valid_until,
                1 if payload.is_verified else 0,
                payload.notes,
                current_user["email"],
            ),
        )
        record_id = cursor.lastrowid

        # If verified, update field_mapping
        if payload.is_verified:
            conn.execute(
                """
                UPDATE field_mapping
                SET unit = ?, is_calibrated = 1, calibration_date = ?, updated_at = ?
                WHERE sensor_key = ?;
                """,
                (
                    payload.calibrated_unit,
                    cal_date,
                    datetime.now(timezone.utc).isoformat(),
                    payload.sensor_key,
                ),
            )

    auth_service.log_audit(
        actor=current_user["email"],
        action="REGISTER_CALIBRATION",
        resource_type="calibration_records",
        resource_id=str(record_id),
        details={"sensor_key": payload.sensor_key, "unit": payload.calibrated_unit},
    )
    return {"status": "ok", "calibration_id": record_id}
