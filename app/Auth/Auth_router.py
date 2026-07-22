from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.Auth.Auth_dependencies import get_current_user
from app.Auth.Auth_Schemas import (
    CurrentUserSchema,
    LoginResponseSchema,
    LoginSchema,
    RefreshTokenSchema,
    RegisterCompanySchema,
    RegisterResponseSchema,
)
from app.Auth.Auth_Service import (
    login,
    logout,
    refresh_access_token,
    register_company,
)
from app.Database.Database import get_db

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=RegisterResponseSchema,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    data: RegisterCompanySchema,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await register_company(data, db)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/login",
    response_model=LoginResponseSchema,
    status_code=status.HTTP_200_OK,
)
async def login_user(
    data: LoginSchema,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await login(data, db)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.post(
    "/refresh",
    status_code=status.HTTP_200_OK,
)
async def refresh(
    data: RefreshTokenSchema,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await refresh_access_token(data.refresh_token, db)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
)
async def logout_user(
    current_user: CurrentUserSchema = Depends(get_current_user),
):
    return await logout(current_user)