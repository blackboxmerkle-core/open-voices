"""Simple email-based authentication suitable for a standalone prototype."""

from __future__ import annotations

import secrets
import sqlite3
import uuid
from fastapi import Cookie, Header, HTTPException, status

from app.database import utc_now_iso

SESSION_COOKIE_NAME = "ov_session"


def login_or_create_user(
    conn: sqlite3.Connection, email: str, display_name: str | None = None
) -> tuple[dict, str]:
    normalized = email.strip().lower()
    if "@" not in normalized or "." not in normalized.split("@")[-1]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide a valid email address.",
        )

    row = conn.execute("SELECT * FROM users WHERE email = ?", (normalized,)).fetchone()
    now = utc_now_iso()
    if row is None:
        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        name = (display_name or normalized.split("@")[0]).strip() or "User"
        conn.execute(
            "INSERT INTO users (id, email, display_name, created_at) VALUES (?, ?, ?, ?)",
            (user_id, normalized, name, now),
        )
        user = {
            "id": user_id,
            "email": normalized,
            "display_name": name,
            "created_at": now,
        }
    else:
        user = dict(row)

    token = f"ovs_{secrets.token_urlsafe(24)}"
    conn.execute(
        "INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
        (token, user["id"], now),
    )
    conn.commit()
    return user, token


def logout_session(conn: sqlite3.Connection, token: str | None) -> None:
    if not token:
        return
    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    conn.commit()


def extract_token(
    authorization: str | None = Header(default=None),
    ov_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return ov_session


def resolve_user(conn: sqlite3.Connection, token: str | None) -> dict | None:
    if not token:
        return None
    row = conn.execute(
        """
        SELECT u.id, u.email, u.display_name, u.created_at
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token = ?
        """,
        (token,),
    ).fetchone()
    return dict(row) if row else None
