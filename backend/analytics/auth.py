"""
AEROsense Authentication Router (`/api/v1/auth`).
Handles login, logout, identity inspection, password changes, and admin bootstrapping.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel

from backend.api.deps import get_auth_service, get_current_user
from backend.services.auth_service import AuthService

logger = logging.getLogger("aerosense.api.auth")
router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    email: str
    password: str = ""


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class BootstrapAdminRequest(BaseModel):
    new_password: str


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role_name: str
    is_active: bool
    must_rotate_password: bool
    last_login_at: Optional[str] = None
    permissions: List[str] = []


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Authenticate user with email and password, returning JWT token and setting httpOnly cookie."""
    user = auth_service.authenticate_user(payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = auth_service.create_access_token(user)
    # Set httpOnly cookie for secure browser sessions
    response.set_cookie(
        key="aerosense_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=24 * 3600,
        path="/",
    )

    auth_service.log_audit(
        actor=user["email"],
        action="LOGIN",
        resource_type="auth",
        resource_id=str(user["id"]),
        status="SUCCESS",
    )

    perms = auth_service.get_role_permissions(user["role_name"])
    user_resp = UserResponse(
        id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        role_name=user["role_name"],
        is_active=bool(user["is_active"]),
        must_rotate_password=bool(user.get("must_rotate_password", False)),
        last_login_at=user.get("last_login_at"),
        permissions=perms,
    )
    return AuthResponse(access_token=token, user=user_resp)


@router.post("/logout")
def logout(
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Clear session cookie and register audit logout."""
    response.delete_cookie(key="aerosense_token", path="/")
    auth_service.log_audit(
        actor=current_user["email"],
        action="LOGOUT",
        resource_type="auth",
        resource_id=str(current_user["id"]),
        status="SUCCESS",
    )
    return {"status": "ok", "message": "Successfully logged out."}


@router.get("/me", response_model=UserResponse)
def get_current_user_profile(
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Retrieve the currently authenticated user's profile and active permissions."""
    return UserResponse(
        id=current_user["id"],
        email=current_user["email"],
        full_name=current_user["full_name"],
        role_name=current_user["role_name"],
        is_active=bool(current_user["is_active"]),
        must_rotate_password=bool(current_user.get("must_rotate_password", False)),
        last_login_at=current_user.get("last_login_at"),
        permissions=current_user.get("permissions", []),
    )


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Change the authenticated user's password."""
    if len(payload.new_password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters long.",
        )

    ok, msg = auth_service.change_password(
        user_id=current_user["id"],
        old_password=payload.old_password,
        new_password=payload.new_password,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    auth_service.log_audit(
        actor=current_user["email"],
        action="CHANGE_PASSWORD",
        resource_type="users",
        resource_id=str(current_user["id"]),
        status="SUCCESS",
    )
    return {"status": "ok", "message": msg}


@router.post("/bootstrap-admin")
def bootstrap_admin_password(
    payload: BootstrapAdminRequest,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Bootstrap the initial admin password when running on a fresh install."""
    if len(payload.new_password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters long.",
        )
    ok, msg = auth_service.bootstrap_admin_password(payload.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"status": "ok", "message": msg}
