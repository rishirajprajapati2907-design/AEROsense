"""
AEROsense Team & RBAC Management Router (`/api/v1/team`).
Provides user administration, role assignment, and permissions inspection.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator

from backend.api.deps import get_auth_service, get_current_user, require_permission
from backend.services.auth_service import AuthService

logger = logging.getLogger("aerosense.api.team")
router = APIRouter(prefix="/team", tags=["Team & RBAC"])


class CreateUserRequest(BaseModel):
    email: str
    full_name: str
    role_name: str = "viewer"
    password: str
    must_rotate_password: bool = False

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        clean = v.strip().lower()
        if "@" not in clean or "." not in clean.split("@")[-1]:
            raise ValueError("Invalid email format.")
        return clean


class UpdateUserRequest(BaseModel):
    full_name: Optional[str] = None
    role_name: Optional[str] = None
    is_active: Optional[bool] = None


@router.get("/users")
def list_team_users(
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:users")),
):
    """List all team accounts with their active role assignments."""
    users = auth_service.list_users()
    for u in users:
        u["permissions"] = auth_service.get_role_permissions(u["role_name"])
    return {"users": users, "total": len(users)}


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_team_user(
    payload: CreateUserRequest,
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:users")),
):
    """Create a new team member account."""
    existing = auth_service.get_user_by_email(str(payload.email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with email '{payload.email}' already exists.",
        )

    roles = {r["role_name"] for r in auth_service.list_roles()}
    if payload.role_name not in roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{payload.role_name}'. Must be one of {sorted(roles)}.",
        )

    if len(payload.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters.",
        )

    user = auth_service.create_user(
        email=str(payload.email),
        full_name=payload.full_name,
        role_name=payload.role_name,
        password=payload.password,
        must_rotate_password=payload.must_rotate_password,
    )

    auth_service.log_audit(
        actor=current_user["email"],
        action="CREATE_USER",
        resource_type="users",
        resource_id=str(user["id"]),
        details={"email": user["email"], "role": user["role_name"]},
    )
    user["permissions"] = auth_service.get_role_permissions(user["role_name"])
    return user


@router.put("/users/{user_id}")
def update_team_user(
    user_id: int,
    payload: UpdateUserRequest,
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:users")),
):
    """Update profile attributes, role, or active status of a user."""
    target = auth_service.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if payload.role_name:
        roles = {r["role_name"] for r in auth_service.list_roles()}
        if payload.role_name not in roles:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role '{payload.role_name}'. Must be one of {sorted(roles)}.",
            )

    updated = auth_service.update_user(
        user_id=user_id,
        full_name=payload.full_name,
        role_name=payload.role_name,
        is_active=payload.is_active,
    )

    auth_service.log_audit(
        actor=current_user["email"],
        action="UPDATE_USER",
        resource_type="users",
        resource_id=str(user_id),
        details={"updates": payload.dict(exclude_none=True)},
    )
    if updated:
        updated["permissions"] = auth_service.get_role_permissions(updated["role_name"])
    return updated


@router.delete("/users/{user_id}")
def delete_team_user(
    user_id: int,
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:users")),
):
    """Delete a team user account (cannot delete the active user account)."""
    if current_user["id"] == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own active user account.",
        )

    target = auth_service.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    auth_service.delete_user(user_id)
    auth_service.log_audit(
        actor=current_user["email"],
        action="DELETE_USER",
        resource_type="users",
        resource_id=str(user_id),
        details={"email": target["email"]},
    )
    return {"status": "ok", "message": f"User {target['email']} deleted."}


@router.get("/roles")
def list_roles_and_permissions(
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:users")),
):
    """List all available roles and their respective permissions."""
    return {"roles": auth_service.list_roles()}


@router.get("/permissions")
def list_all_permissions(
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("manage:users")),
):
    """List system catalog of all distinct permissions."""
    return {"permissions": auth_service.list_permissions()}
