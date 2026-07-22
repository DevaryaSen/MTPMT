import json
import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.Auth.Auth_Schemas import (
    CurrentUserSchema,
    LoginResponseSchema,
    LoginSchema,
    RegisterCompanySchema,
    RegisterResponseSchema,
    UserInTokenSchema,
)
from app.Auth.Auth_utils import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.Database.Models import Company, Permission, RolePermission, User
from app.Database.Redis import redis_client


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

async def get_user_permissions(user_id: uuid.UUID, role_id: Optional[int], is_root: bool, db: AsyncSession) -> list[str]:
    """
    Fetch permissions for a user.
    Root user gets ALL permissions without hitting role tables.
    Everyone else gets permissions from their role.
    Results are cached in Redis.
    """
    # check Redis cache first
    cache_key = f"perms:{str(user_id)}"
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached)

    # root gets everything
    if is_root:
        result = await db.execute(select(Permission.name))
        permissions = result.scalars().all()
    else:
        if not role_id:
            return []
        result = await db.execute(
            select(Permission.name)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
        permissions = result.scalars().all()

    permissions_list = list(permissions)

    # cache in Redis for 1 hour
    # busted when role changes — see users service
    await redis_client.set(cache_key, json.dumps(permissions_list), ex=3600)

    return permissions_list


async def build_token_pair(user: User, permissions: list[str]) -> dict:
    """
    Create access + refresh token for a user.
    Extracted as helper because both login and refresh need this.
    """
    access_token = create_access_token(
        user_id=user.id,
        company_id=user.company_id,
        username=user.username,
        email=user.email,
        is_root=user.is_root,
        permissions=permissions,
    )
    refresh_token = create_refresh_token(user_id=user.id)

    # store refresh token in Redis so we can invalidate it on logout
    # key: refresh:{user_id}, value: the token itself
    await redis_client.set(
        f"refresh:{str(user.id)}",
        refresh_token,
        ex=60 * 60 * 24 * 7,  # 7 days in seconds
    )

    return {"access_token": access_token, "refresh_token": refresh_token}


# ─────────────────────────────────────────────
# REGISTER COMPANY
# creates company + root user in one transaction
# ─────────────────────────────────────────────

async def register_company(data: RegisterCompanySchema, db: AsyncSession) -> RegisterResponseSchema:
    # check company email not already taken
    existing_company = await db.execute(
        select(Company).where(Company.email == data.company_email)
    )
    if existing_company.scalar_one_or_none():
        raise ValueError("Company email already registered")

    # check user email not already taken
    existing_user = await db.execute(
        select(User).where(User.email == data.email)
    )
    if existing_user.scalar_one_or_none():
        raise ValueError("Email already registered")

    # check username not taken
    existing_username = await db.execute(
        select(User).where(User.username == data.username)
    )
    if existing_username.scalar_one_or_none():
        raise ValueError("Username already taken")

    # create company
    company = Company(
        name=data.company_name,
        email=data.company_email,
    )
    db.add(company)
    await db.flush()  # flush to get company.id without committing yet

    # create root user
    user = User(
        company_id=company.id,
        email=data.email,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        username=data.username,
        is_root=True,           # this is the only place is_root=True is ever set
        role_id=None,           # root has no role, bypasses permission checks
        reports_to=None,        # root reports to nobody
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # root gets all permissions
    permissions = await get_user_permissions(user.id, user.role_id, user.is_root, db)

    tokens = await build_token_pair(user, permissions)

    return RegisterResponseSchema(
        **tokens,
        user=UserInTokenSchema(
            id=user.id,
            full_name=user.full_name,
            username=user.username,
            email=user.email,
            is_root=user.is_root,
            permissions=permissions,
        ),
    )


# ─────────────────────────────────────────────
# LOGIN
# ─────────────────────────────────────────────

async def login(data: LoginSchema, db: AsyncSession) -> LoginResponseSchema:
    # find user by email
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    # same error for wrong email or wrong password
    # never tell the client which one is wrong — security
    if not user or not verify_password(data.password, user.hashed_password):
        raise ValueError("Invalid email or password")

    if not user.is_active:
        raise ValueError("Account deactivated. Contact your admin.")

    permissions = await get_user_permissions(user.id, user.role_id, user.is_root, db)
    tokens = await build_token_pair(user, permissions)

    return LoginResponseSchema(
        **tokens,
        user=UserInTokenSchema(
            id=user.id,
            full_name=user.full_name,
            username=user.username,
            email=user.email,
            is_root=user.is_root,
            permissions=permissions,
        ),
    )


# ─────────────────────────────────────────────
# REFRESH TOKEN
# ─────────────────────────────────────────────

async def refresh_access_token(refresh_token: str, db: AsyncSession) -> dict:
    payload = decode_refresh_token(refresh_token)
    if not payload:
        raise ValueError("Invalid or expired refresh token")

    user_id = payload.get("user_id")

    # check if this refresh token is still valid in Redis
    # if user logged out, Redis entry is deleted → token is invalid
    stored_token = await redis_client.get(f"refresh:{user_id}")
    if not stored_token or stored_token != refresh_token:
        raise ValueError("Refresh token has been revoked")

    # fetch fresh user from DB
    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise ValueError("User not found or deactivated")

    permissions = await get_user_permissions(user.id, user.role_id, user.is_root, db)

    # issue new access token only, keep same refresh token
    access_token = create_access_token(
        user_id=user.id,
        company_id=user.company_id,
        username=user.username,
        email=user.email,
        is_root=user.is_root,
        permissions=permissions,
    )

    return {"access_token": access_token, "token_type": "bearer"}


# ─────────────────────────────────────────────
# LOGOUT
# ─────────────────────────────────────────────

async def logout(current_user: CurrentUserSchema) -> dict:
    # delete refresh token from Redis
    # next time they try to refresh it will fail
    await redis_client.delete(f"refresh:{str(current_user.user_id)}")

    # delete permissions cache too
    await redis_client.delete(f"perms:{str(current_user.user_id)}")

    return {"message": "Logged out successfully"}