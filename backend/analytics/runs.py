"""
AEROsense Execution Runs Ledger Router (`/api/v1/runs`).
Exposes background sync, anomaly detection, training, and report run histories.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.api.deps import get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager
from backend.services.runs_service import RunsService

logger = logging.getLogger("aerosense.api.runs")
router = APIRouter(prefix="/runs", tags=["Runs"])


@router.get("")
def list_execution_runs(
    run_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    current_user: Dict[str, Any] = Depends(require_permission("read:telemetry")),
) -> Dict[str, Any]:
    """List background job execution runs."""
    runs_svc = RunsService(db_mgr)
    runs = runs_svc.list_runs(run_type=run_type, status=status, limit=limit)
    return {"runs": runs, "total": len(runs)}


@router.get("/{run_id}")
def get_run_detail(
    run_id: str,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    current_user: Dict[str, Any] = Depends(require_permission("read:telemetry")),
) -> Dict[str, Any]:
    """Retrieve detailed execution trace for a single run."""
    runs_svc = RunsService(db_mgr)
    runs = runs_svc.list_runs(limit=1000)
    match = next((r for r in runs if r["run_id"] == run_id), None)
    if not match:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
    return match
