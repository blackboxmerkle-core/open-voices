from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import uuid
from fastapi import Cookie, Header, HTTPException, status

from app.database import utc_now_iso

SESSION_COOKIE_NAME = "ov_session"

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"

def verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    try:
        _, salt_hex, dk_hex = stored_hash.split("$")
        salt = bytes.fromhex(salt_hex)
        dk = bytes.fromhex(dk_hex)
        new_dk = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(new_dk, dk)
    except Exception:
        return False

def safe_next_url(next_url: str | None, default: str = '/dashboard') -> str:
    if next_url and isinstance(next_url, str) and next_url.startswith('/') and not next_url.startswith('//') and '\\' not in next_url and '://' not in next_url:
        return next_url
    return default

def register_user(conn: sqlite3.Connection, email: str, password: str, display_name: str | None = None) -> tuple[dict, str]:
    email = email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Invalid email format.")
    if len(password) < 8:
        raise HTTPException(status_code=422, detail="Password must be at least 8 characters.")
    
    existing = conn.execute("SELECT id, password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if existing:
        legacy_id = existing["id"]
        has_data = any(
            conn.execute(q, (legacy_id,)).fetchone()
            for q in (
                "SELECT 1 FROM minute_balances WHERE user_id = ?",
                "SELECT 1 FROM renders WHERE user_id = ?",
                "SELECT 1 FROM licences WHERE holder_id = ?",
            )
        )
        if existing["password_hash"] or has_data:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        # Replace an empty account left over from the earlier passwordless sign-in.
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (legacy_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (legacy_id,))
    
    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    now = utc_now_iso()
    name = (display_name or "").strip() or email.split("@")[0]
    conn.execute(
        "INSERT INTO users (id, email, display_name, created_at, password_hash) VALUES (?, ?, ?, ?, ?)",
        (user_id, email, name, now, hash_password(password))
    )
    token = f"ovs_{secrets.token_urlsafe(24)}"
    conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, user_id, now))
    conn.commit()
    return {"id": user_id, "email": email, "display_name": name, "created_at": now}, token

def authenticate_user(conn: sqlite3.Connection, email: str, password: str) -> tuple[dict, str]:
    email = email.strip().lower()
    row = conn.execute("SELECT id, email, display_name, created_at, password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not row["password_hash"] or not verify_password(password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    
    token = f"ovs_{secrets.token_urlsafe(24)}"
    conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, row["id"], utc_now_iso()))
    conn.commit()
    return {k: row[k] for k in ["id", "email", "display_name", "created_at"]}, token

def logout_session(conn: sqlite3.Connection, token: str | None) -> None:
    if token:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()

def extract_token(authorization: str | None = Header(default=None), ov_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)) -> str | None:
    return authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else ov_session

def resolve_user(conn: sqlite3.Connection, token: str | None) -> dict | None:
    if not token: return None
    row = conn.execute("SELECT u.id, u.email, u.display_name, u.created_at FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?", (token,)).fetchone()
    return dict(row) if row else None
