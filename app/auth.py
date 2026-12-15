"""Authentication helpers (bcrypt + JWT) and /api/auth/* routes."""
from __future__ import annotations

import asyncio
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.config import JWT_ALGORITHM, JWT_EXPIRE_MINUTES, JWT_SECRET_KEY, get_db_path
from app.db import check_rate_limit

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: int, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def _fetch_user_and_check_revoked(user_id: int, jti: str | None):
    conn = sqlite3.connect(get_db_path())
    try:
        conn.row_factory = sqlite3.Row
        if jti:
            revoked = conn.execute("SELECT 1 FROM revoked_tokens WHERE jti = ?", (jti,)).fetchone()
            if revoked:
                return None
        return conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> dict:
    auth_err = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise auth_err
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id = int(payload.get("sub", ""))
        jti = payload.get("jti")
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, ValueError):
        raise auth_err

    row = await asyncio.to_thread(_fetch_user_and_check_revoked, user_id, jti)
    if not row:
        raise auth_err
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "created_at": row["created_at"],
    }


def verify_thread_owner(thread_id: str, user_id: int):
    conn = sqlite3.connect(get_db_path())
    try:
        row = conn.execute(
            "SELECT user_id FROM user_threads WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Thread not found.")
    if row[0] != user_id:
        raise HTTPException(status_code=403, detail="You do not have access to this thread.")


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=4, max_length=160)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


@auth_router.post("/register", status_code=status.HTTP_201_CREATED)
async def register_user(req: RegisterRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    await asyncio.to_thread(check_rate_limit, f"register:{client_ip}", 10, 60)

    email = req.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    name = req.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name is required.")

    created_at = datetime.now(timezone.utc).isoformat()
    pw_hash = await asyncio.to_thread(hash_password, req.password)

    def _insert_user():
        conn = sqlite3.connect(get_db_path())
        try:
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                raise HTTPException(status_code=409, detail="An account with this email already exists.")
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (name, email, pw_hash, created_at),
            )
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    user_id = await asyncio.to_thread(_insert_user)
    token = create_access_token(user_id, email)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user_id, "name": name, "email": email, "created_at": created_at},
    }


@auth_router.post("/login")
async def login_user(req: LoginRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    await asyncio.to_thread(check_rate_limit, f"login:{client_ip}", 15, 60)

    email = req.email.strip().lower()

    def _get_user():
        conn = sqlite3.connect(get_db_path())
        try:
            conn.row_factory = sqlite3.Row
            return conn.execute(
                "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
                (email,),
            ).fetchone()
        finally:
            conn.close()

    row = await asyncio.to_thread(_get_user)
    valid = bool(row) and await asyncio.to_thread(verify_password, req.password, row["password_hash"])
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = create_access_token(row["id"], row["email"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "created_at": row["created_at"],
        },
    }


@auth_router.get("/me")
async def auth_me(user: dict = Depends(get_current_user)):
    return user


@auth_router.post("/refresh")
async def refresh_token(user: dict = Depends(get_current_user)):
    """Issue a fresh access token for an authenticated user."""
    token = create_access_token(user["id"], user["email"])
    return {"access_token": token, "token_type": "bearer", "user": user}


@auth_router.post("/logout")
async def logout_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    user: dict = Depends(get_current_user),
):
    """Revoke the current JWT token."""
    if credentials:
        try:
            payload = jwt.decode(credentials.credentials, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
            jti = payload.get("jti")
            exp = int(payload.get("exp", 0))
            if jti:
                def _revoke():
                    conn = sqlite3.connect(get_db_path())
                    try:
                        conn.execute(
                            "INSERT OR IGNORE INTO revoked_tokens (jti, exp) VALUES (?, ?)",
                            (jti, exp),
                        )
                        conn.execute("DELETE FROM revoked_tokens WHERE exp < ?", (int(time.time()),))
                        conn.commit()
                    finally:
                        conn.close()
                await asyncio.to_thread(_revoke)
        except jwt.InvalidTokenError:
            pass
    return {"status": "logged_out"}
