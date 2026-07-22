import uuid
from pydantic import BaseModel, EmailStr, Field
from typing import Optional


# ─────────────────────────────────────────────
# REQUEST SCHEMAS (what client sends to server)
# ─────────────────────────────────────────────

class RegisterCompanySchema(BaseModel):
    # company info
    company_name: str = Field(..., min_length=2, max_length=255)
    company_email: EmailStr

    # owner info
    full_name: str = Field(..., min_length=2, max_length=255)
    username: str = Field(..., min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8)


class LoginSchema(BaseModel):
    email: EmailStr
    password: str


class RefreshTokenSchema(BaseModel):
    refresh_token: str


# ─────────────────────────────────────────────
# RESPONSE SCHEMAS (what server sends back)
# ─────────────────────────────────────────────

class TokenSchema(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserInTokenSchema(BaseModel):
    # this is the user object returned inside login response
    # NOT the full user profile, just enough for the frontend
    id: uuid.UUID
    full_name: str
    username: str
    email: str
    is_root: bool
    permissions: list[str]

    class Config:
        from_attributes = True


class LoginResponseSchema(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserInTokenSchema


class RegisterResponseSchema(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserInTokenSchema


# ─────────────────────────────────────────────
# INTERNAL SCHEMA (used inside the app only)
# this is what get_current_user returns
# every endpoint gets this object as current_user
# ─────────────────────────────────────────────

class CurrentUserSchema(BaseModel):
    user_id: uuid.UUID
    company_id: uuid.UUID
    username: str
    email: str
    is_root: bool
    permissions: set[str]   # set not list — O(1) lookup when checking permissions

    class Config:
        from_attributes = True