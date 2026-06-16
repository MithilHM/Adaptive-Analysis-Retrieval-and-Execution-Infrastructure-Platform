from enum import Enum
from typing import List
from fastapi import Depends, HTTPException, status
from .jwt import get_current_user, TokenData

class Role(str, Enum):
    ADMIN = "ADMIN"
    DEVELOPER = "DEVELOPER"
    ANALYST = "ANALYST"
    READONLY = "READONLY"

class Permission(str, Enum):
    QUERY_SUBMIT = "QUERY_SUBMIT"
    QUERY_READ = "QUERY_READ"
    METRICS_READ = "METRICS_READ"
    ADMIN_ACCESS = "ADMIN_ACCESS"
    SYSTEM_CONFIG = "SYSTEM_CONFIG"

ROLE_PERMISSIONS = {
    Role.ADMIN: [
        Permission.QUERY_SUBMIT,
        Permission.QUERY_READ,
        Permission.METRICS_READ,
        Permission.ADMIN_ACCESS,
        Permission.SYSTEM_CONFIG,
    ],
    Role.DEVELOPER: [
        Permission.QUERY_SUBMIT,
        Permission.QUERY_READ,
        Permission.METRICS_READ,
        Permission.SYSTEM_CONFIG,
    ],
    Role.ANALYST: [
        Permission.QUERY_SUBMIT,
        Permission.QUERY_READ,
        Permission.METRICS_READ,
    ],
    Role.READONLY: [
        Permission.QUERY_READ,
    ]
}

def require_permission(permission: Permission):
    """Dependency checker to enforce permissions based on roles."""
    def dependency(token_data: TokenData = Depends(get_current_user)):
        user_roles = token_data.roles
        
        # Admin by default bypasses/has all permissions
        if "ADMIN" in user_roles or Role.ADMIN in user_roles:
            return token_data
            
        has_permission = False
        for role_name in user_roles:
            try:
                role = Role(role_name.upper())
                if permission in ROLE_PERMISSIONS.get(role, []):
                    has_permission = True
                    break
            except ValueError:
                # Role not found in standard enum
                continue
                
        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission.value}",
            )
        return token_data
    return dependency
