"""
AEROsense System Audit & Activity Logs Router (`/api/v1/activity-logs`).
Provides queryable audit records for administrative compliance and operations visibility.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from backend.api.deps import get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager

logger = logging.getLogger("aerosense.api.activity_logs")
router = APIRouter(prefix="/activity-logs", tags=["Activity Logs"])


@router.get("")
def list_activity_logs(
    actor: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    current_user: Dict[str, Any] = Depends(require_permission("read:telemetry")),
) -> Dict[str, Any]:
    """Retrieve filtered system activity and audit events."""
    clauses = []
    params: List[Any] = []

    if actor:
        clauses.append("actor LIKE ?")
        params.append(f"%{actor}%")
    if action:
        clauses.append("action = ?")
        params.append(action.upper())
    if resource_type:
        clauses.append("resource_type = ?")
        params.append(resource_type)

    where_sql = f"WHERE {' AND '.join(clauses)} " if clauses else ""
    sql = f"SELECT * FROM audit_logs {where_sql}ORDER BY created_at DESC LIMIT ?;"
    params.append(limit)

    with db_mgr.get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        logs = []
        for r in rows:
            item = dict(r)
            if item.get("details_json"):
                try:
                    item["details"] = json.loads(item["details_json"])
                except Exception:
                    item["details"] = None
            else:
                item["details"] = None
            logs.append(item)

    return {"logs": logs, "total": len(logs)}
