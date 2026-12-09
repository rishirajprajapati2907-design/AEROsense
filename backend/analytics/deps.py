"""
AEROsense API Dependencies.
Provides FastAPI request dependencies for database management, authentication, and RBAC.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.database.db_connection import DatabaseConnectionManager, default_db_manager
from backend.services.auth_service import AuthService

security_bearer = HTTPBearer(auto_error=False)


def get_db_manager(request: Request) -> DatabaseConnectionManager:
    """Retrieve database manager configured on app state, falling back to default."""
    return getattr(request.app.state, "db_manager", default_db_manager)


def get_auth_service(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> AuthService:
    """Provide AuthService instance with request database connection."""
    return AuthService(db_mgr)


async def get_current_user_optional(
    request: Request,
    auth_service: AuthService = Depends(get_auth_service),
    bearer_creds: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
) -> Optional[Dict[str, Any]]:
    """
    Attempt to extract authenticated user from:
    1. HTTP Bearer authorization header
    2. `aerosense_token` HTTP cookie
    """
    token: Optional[str] = None
    if bearer_creds and bearer_creds.credentials:
        token = bearer_creds.credentials
    elif "aerosense_token" in request.cookies:
        token = request.cookies.get("aerosense_token")

    if not token:
        return None

    payload = auth_service.decode_access_token(token)
    if not payload or "sub" not in payload:
        return None

    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError):
        return None

    user = auth_service.get_user_by_id(user_id)
    if not user or not user.get("is_active"):
        return None

    # Attach permissions
    user["permissions"] = auth_service.get_role_permissions(user["role_name"])
    return user


async def get_current_user(
    user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
) -> Dict[str, Any]:
    """Require valid authenticated user; raises HTTP 401 Unauthorized if missing."""
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a valid Bearer token or sign in.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_permission(permission_key: str) -> Callable:
    """Dependency factory ensuring current user has a specific permission."""

    async def _permission_guard(
        user: Dict[str, Any] = Depends(get_current_user),
        auth_service: AuthService = Depends(get_auth_service),
    ) -> Dict[str, Any]:
        if not auth_service.user_has_permission(user["role_name"], permission_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: permission '{permission_key}' is required.",
            )
        return user

    return _permission_guard


def require_role(*roles: str) -> Callable:
    """Dependency factory ensuring current user possesses one of the allowed roles."""

    async def _role_guard(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if user.get("role_name") not in roles and "admin" not in roles and user.get("role_name") != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: role must be one of {roles}.",
            )
        return user

    return _role_guard
