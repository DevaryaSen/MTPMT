from typing import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.Auth.Auth_Schemas import CurrentUserSchema
from app.Auth.Auth_utils import decode_access_token
from app.Database.Redis import redis_client


# tells FastAPI where to find the token
# when you add this to an endpoint FastAPI auto-reads Authorization: Bearer <token>
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_user(token: str = Depends(oauth2_scheme)) -> CurrentUserSchema:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if not payload:
        raise credentials_exception

    # check if token is blacklisted
    # jti is the unique id we put in every token at creation
    jti = payload.get("jti")
    if jti:
        is_blacklisted = await redis_client.get(f"blacklist:{jti}")
        if is_blacklisted:
            raise credentials_exception

    return CurrentUserSchema(
        user_id=payload["user_id"],
        company_id=payload["company_id"],
        username=payload["username"],
        email=payload["email"],
        is_root=payload["is_root"],
        permissions=set(payload["permissions"]),  # list → set for O(1) lookup
    )


def require_permission(permission: str) -> Callable:
    """
    Use this on any endpoint that needs a specific permission.

    Usage:
        @router.post("/projects")
        async def create_project(
            user = Depends(require_permission("project.create"))
        ):

    Root user bypasses all checks.
    Everyone else needs the permission in their set.
    """
    async def dependency(current_user: CurrentUserSchema = Depends(get_current_user)) -> CurrentUserSchema:
        if current_user.is_root:
            return current_user     # root bypasses everything
        if permission not in current_user.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permission: {permission}",
            )
        return current_user
    return dependency
