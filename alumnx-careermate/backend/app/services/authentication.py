import hashlib
import hmac
import os
import re
import secrets
import time
import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database import get_connection, is_integrity_error


TOKEN_ISSUER = "alumnx-careermate"
TOKEN_LIFETIME_SECONDS = 60 * 60
PBKDF2_ITERATIONS = 600_000
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: str
    role: str = "user"
    display_name: str | None = None


def _secret_key() -> str:
    secret = os.getenv("AUTH_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured. Set a random AUTH_SECRET_KEY of at least 32 characters.",
        )
    return secret


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${derived.hex()}"


_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(24))


def verify_password(password: str, encoded_hash: str | None) -> bool:
    if not encoded_hash:
        return False
    try:
        algorithm, rounds, salt_hex, digest_hex = encoded_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        derived = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(rounds),
        )
        return hmac.compare_digest(derived.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _issue_token(user: AuthenticatedUser) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": user.id,
            "iss": TOKEN_ISSUER,
            "iat": now,
            "exp": now + TOKEN_LIFETIME_SECONDS,
        },
        _secret_key(),
        algorithm="HS256",
    )


def _public_user(user: AuthenticatedUser) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "display_name": user.display_name,
    }


def create_account(email: str, password: str, display_name: str | None = None) -> dict:
    normalized_email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized_email):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    if len(password) < 12:
        raise HTTPException(status_code=422, detail="Password must be at least 12 characters")
    if len(password) > 128:
        raise HTTPException(status_code=422, detail="Password must be at most 128 characters")

    _secret_key()
    user = AuthenticatedUser(
        id=str(uuid.uuid4()),
        email=normalized_email,
        role="user",
        display_name=(display_name or "").strip()[:100] or None,
    )
    try:
        with get_connection() as connection:
            connection.execute(
                "INSERT INTO users (id, email, password_hash, role, display_name) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    user.id,
                    user.email,
                    hash_password(password),
                    user.role,
                    user.display_name,
                ),
            )
    except Exception as exc:
        if not is_integrity_error(exc):
            raise
        raise HTTPException(
            status_code=409, detail="An account with this email already exists"
        ) from exc
    return {"access_token": _issue_token(user), "token_type": "bearer", "user": _public_user(user)}


def authenticate_account(email: str, password: str) -> dict:
    normalized_email = email.strip().lower()
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, email, password_hash, role, display_name FROM users "
            "WHERE LOWER(email) = LOWER(?)",
            (normalized_email,),
        ).fetchone()
    encoded_hash = row["password_hash"] if row else _DUMMY_PASSWORD_HASH
    if not verify_password(password, encoded_hash) or not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = AuthenticatedUser(
        id=row["id"],
        email=row["email"],
        role=row["role"],
        display_name=row["display_name"],
    )
    return {"access_token": _issue_token(user), "token_type": "bearer", "user": _public_user(user)}


def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to access this resource",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = jwt.decode(
            credentials.credentials,
            _secret_key(),
            algorithms=["HS256"],
            issuer=TOKEN_ISSUER,
            options={"require": ["exp", "iat", "sub", "iss"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, email, role, display_name FROM users WHERE id = ?",
            (claims["sub"],),
        ).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account no longer exists",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return AuthenticatedUser(
        id=row["id"],
        email=row["email"],
        role=row["role"],
        display_name=row["display_name"],
    )


def require_admin(user: AuthenticatedUser = Depends(get_authenticated_user)) -> AuthenticatedUser:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user
