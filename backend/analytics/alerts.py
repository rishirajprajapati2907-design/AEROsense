"""
AEROsense Alert Rules & Incidents Router (`/api/v1/alerts`).
Provides management of threshold rules, real-time alert events, and lifecycle acknowledgment.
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

logger = logging.getLogger("aerosense.api.alerts")
router = APIRouter(prefix="/alerts", tags=["Alerts"])


class AlertRuleCreateRequest(BaseModel):
    rule_name: str
    sensor_key: str
    condition_op: str = "gt"
    warning_threshold: Optional[float] = None
    critical_threshold: Optional[float] = None
    cooldown_minutes: int = 15
    severity: str = "WARNING"
    is_enabled: bool = True


class AlertRuleUpdateRequest(BaseModel):
    rule_name: Optional[str] = None
    warning_threshold: Optional[float] = None
    critical_threshold: Optional[float] = None
    cooldown_minutes: Optional[int] = None
    severity: Optional[str] = None
    is_enabled: Optional[bool] = None


@router.get("/rules")
def list_alert_rules(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """List all configured threshold alert rules."""
    with db_mgr.get_connection() as conn:
        rows = conn.execute("SELECT * FROM alert_rules ORDER BY id ASC;").fetchall()
        rules = [dict(r) for r in rows]
    return {"rules": rules, "total": len(rules)}


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_alert_rule(
    payload: AlertRuleCreateRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:alerts")),
) -> Dict[str, Any]:
    """Create a new threshold alert rule."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_mgr.transaction() as conn:
        cursor = conn.execute(
            """
            INSERT INTO alert_rules (
                rule_name, sensor_key, condition_op, warning_threshold,
                critical_threshold, cooldown_minutes, severity, is_enabled,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                payload.rule_name,
                payload.sensor_key,
                payload.condition_op,
                payload.warning_threshold,
                payload.critical_threshold,
                payload.cooldown_minutes,
                payload.severity.upper(),
                1 if payload.is_enabled else 0,
                now_iso,
                now_iso,
            ),
        )
        rule_id = cursor.lastrowid

    auth_service.log_audit(
        actor=current_user["email"],
        action="CREATE_ALERT_RULE",
        resource_type="alert_rules",
        resource_id=str(rule_id),
        details=payload.dict(),
    )
    return {"status": "ok", "rule_id": rule_id}


@router.put("/rules/{rule_id}")
def update_alert_rule(
    rule_id: int,
    payload: AlertRuleUpdateRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:alerts")),
) -> Dict[str, Any]:
    """Update threshold limits or toggle an alert rule."""
    fields = []
    params = []
    if payload.rule_name is not None:
        fields.append("rule_name = ?")
        params.append(payload.rule_name)
    if payload.warning_threshold is not None:
        fields.append("warning_threshold = ?")
        params.append(payload.warning_threshold)
    if payload.critical_threshold is not None:
        fields.append("critical_threshold = ?")
        params.append(payload.critical_threshold)
    if payload.cooldown_minutes is not None:
        fields.append("cooldown_minutes = ?")
        params.append(payload.cooldown_minutes)
    if payload.severity is not None:
        fields.append("severity = ?")
        params.append(payload.severity.upper())
    if payload.is_enabled is not None:
        fields.append("is_enabled = ?")
        params.append(1 if payload.is_enabled else 0)

    if not fields:
        return {"status": "noop"}

    now_iso = datetime.now(timezone.utc).isoformat()
    fields.append("updated_at = ?")
    params.append(now_iso)
    params.append(rule_id)

    with db_mgr.transaction() as conn:
        cursor = conn.execute(f"UPDATE alert_rules SET {', '.join(fields)} WHERE id = ?;", params)
        if cursor.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found.")

    auth_service.log_audit(
        actor=current_user["email"],
        action="UPDATE_ALERT_RULE",
        resource_type="alert_rules",
        resource_id=str(rule_id),
        details=payload.dict(exclude_none=True),
    )
    return {"status": "ok", "rule_id": rule_id}


@router.delete("/rules/{rule_id}")
def delete_alert_rule(
    rule_id: int,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:alerts")),
) -> Dict[str, Any]:
    """Delete an alert rule."""
    with db_mgr.transaction() as conn:
        cursor = conn.execute("DELETE FROM alert_rules WHERE id = ?;", (rule_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found.")

    auth_service.log_audit(
        actor=current_user["email"],
        action="DELETE_ALERT_RULE",
        resource_type="alert_rules",
        resource_id=str(rule_id),
    )
    return {"status": "ok", "message": f"Rule {rule_id} deleted."}


@router.get("/events")
def list_alert_events(
    status: Optional[str] = Query(None, description="Filter: OPEN, ACKNOWLEDGED, RESOLVED"),
    severity: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """List historical alert trigger events."""
    clauses = []
    params: List[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status.upper())
    if severity:
        clauses.append("severity = ?")
        params.append(severity.upper())

    where_sql = f"WHERE {' AND '.join(clauses)} " if clauses else ""
    sql = f"SELECT * FROM alert_events {where_sql}ORDER BY triggered_at DESC LIMIT ?;"
    params.append(limit)

    with db_mgr.get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        events = [dict(r) for r in rows]

    return {"events": events, "count": len(events)}


@router.post("/events/{event_id}/acknowledge")
def acknowledge_alert_event(
    event_id: int,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:alerts")),
) -> Dict[str, Any]:
    """Acknowledge an open alert incident."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_mgr.transaction() as conn:
        cursor = conn.execute(
            """
            UPDATE alert_events
            SET status = 'ACKNOWLEDGED', acknowledged_at = ?, acknowledged_by = ?
            WHERE id = ? AND status = 'OPEN';
            """,
            (now_iso, current_user["email"], event_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found or not open.")

    auth_service.log_audit(
        actor=current_user["email"],
        action="ACKNOWLEDGE_ALERT",
        resource_type="alert_events",
        resource_id=str(event_id),
    )
    return {"status": "ok", "event_id": event_id}


@router.post("/events/{event_id}/resolve")
def resolve_alert_event(
    event_id: int,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:alerts")),
) -> Dict[str, Any]:
    """Resolve an active alert incident."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_mgr.transaction() as conn:
        cursor = conn.execute(
            """
            UPDATE alert_events
            SET status = 'RESOLVED', resolved_at = ?
            WHERE id = ? AND status IN ('OPEN', 'ACKNOWLEDGED');
            """,
            (now_iso, event_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found or already resolved.")

    auth_service.log_audit(
        actor=current_user["email"],
        action="RESOLVE_ALERT",
        resource_type="alert_events",
        resource_id=str(event_id),
    )
    return {"status": "ok", "event_id": event_id}
