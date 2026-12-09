"""
AEROsense Workspace Settings & AQI Readiness Router (`/api/v1/settings`).
Manages system configuration, regulatory standard selection, and scientific readiness gate.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.api.deps import get_auth_service, get_current_user, get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager
from backend.services.aqi_readiness import AQIReadinessService, VALID_AQI_STANDARDS
from backend.services.auth_service import AuthService

logger = logging.getLogger("aerosense.api.settings")
router = APIRouter(prefix="/settings", tags=["Settings"])


class UpdateSettingsRequest(BaseModel):
    settings: Dict[str, str]


@router.get("")
def get_settings(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """Retrieve all workspace configuration settings."""
    with db_mgr.get_connection() as conn:
        rows = conn.execute("SELECT setting_key, setting_value, category, updated_at FROM app_settings;").fetchall()
        settings = {r["setting_key"]: r["setting_value"] for r in rows}

    return {
        "settings": settings,
        "valid_aqi_standards": list(VALID_AQI_STANDARDS),
    }


@router.put("")
def update_settings(
    payload: UpdateSettingsRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:settings")),
) -> Dict[str, Any]:
    """Update system settings with audit logging."""
    now_iso = datetime.now(timezone.utc).isoformat()

    # Validate AQI standard if updated
    if "aqi_standard" in payload.settings:
        std = payload.settings["aqi_standard"].strip()
        if std and std not in VALID_AQI_STANDARDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid AQI standard '{std}'. Must be one of {VALID_AQI_STANDARDS} or empty.",
            )

    with db_mgr.transaction() as conn:
        for k, v in payload.settings.items():
            conn.execute(
                """
                INSERT INTO app_settings (setting_key, setting_value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value, updated_at = excluded.updated_at;
                """,
                (k, str(v), now_iso),
            )

    auth_service.log_audit(
        actor=current_user["email"],
        action="UPDATE_SETTINGS",
        resource_type="app_settings",
        details=payload.settings,
    )
    return {"status": "ok", "updated": list(payload.settings.keys())}


@router.get("/aqi-readiness")
def get_aqi_readiness_audit(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """
    Evaluate the 5 scientific requirements necessary to calculate and display AQI.
    Enforces that PM2.5 and CO have verified, non-expired reference calibrations.
    """
    readiness_svc = AQIReadinessService(db_mgr)
    return readiness_svc.evaluate()
