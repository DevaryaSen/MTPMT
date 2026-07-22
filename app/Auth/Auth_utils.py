import uuid
from datetime import UTC, datetime, timedelta
from typing import Optional

from jose import jwt, JWTError, ExpiredSignatureError
from pwdlib import PasswordHash

from app.core.Config import settings


# ─────────────────────────────────────────────
# PASSWORD HASHING
# PasswordHash.recommended() uses bcrypt by default
# pwdlib is the actively maintained successor to passlib
# ─────────────────────────────────────────────

pwd_context = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# ─────────────────────────────────────────────
# JWT
# access token  → short lived (30 min), has permissions
# refresh token → long lived (7 days), minimal payload
# jti           → unique id per token, used for blacklisting on logout
# ─────────────────────────────────────────────

def create_access_token(
    user_id: uuid.UUID,
    company_id: uuid.UUID,
    username: str,
    email: str,
    is_root: bool,
    permissions: list[str],
) -> str:
    expire = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "user_id": str(user_id),
        "company_id": str(company_id),
        "username": username,
        "email": email,
        "is_root": is_root,
        "permissions": permissions,
        "exp": expire,
        "jti": str(uuid.uuid4()),   # unique token id for blacklisting
        "type": "access",
    }

    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(user_id: uuid.UUID) -> str:
    expire = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    payload = {
        "user_id": str(user_id),
        "exp": expire,
        "jti": str(uuid.uuid4()),
        "type": "refresh",
    }

    return jwt.encode(payload, settings.REFRESH_SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        # make sure it's actually an access token not a refresh token
        if payload.get("type") != "access":
            return None
        return payload
    except ExpiredSignatureError:
        return None
    except JWTError:
        return None


def decode_refresh_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.REFRESH_SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "refresh":
            return None
        return payload
    except ExpiredSignatureError:
        return None
    except JWTError:
        return None