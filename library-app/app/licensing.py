"""Licence issuance and lookup for voice samples and script renders."""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from app.database import row_to_dict, utc_now_iso


def issue_licence(
    conn: sqlite3.Connection,
    *,
    licence_type: str,
    voice_id: str,
    holder_id: str,
    content_sha256: str,
    terms: str,
    payment_ref: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    licence_id = f"lic_{uuid.uuid4().hex[:14]}"
    now = utc_now_iso()
    meta = metadata or {}
    conn.execute(
        """
        INSERT INTO licences (
            id, licence_type, voice_id, holder_id, content_sha256,
            terms, payment_ref, metadata_json, issued_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            licence_id,
            licence_type,
            voice_id,
            holder_id,
            content_sha256,
            terms,
            payment_ref,
            json.dumps(meta),
            now,
        ),
    )
    conn.commit()
    return {
        "id": licence_id,
        "licence_type": licence_type,
        "voice_id": voice_id,
        "holder_id": holder_id,
        "content_sha256": content_sha256,
        "terms": terms,
        "payment_ref": payment_ref,
        "metadata": meta,
        "issued_at": now,
    }


def get_licence(conn: sqlite3.Connection, licence_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM licences WHERE id = ?", (licence_id,)).fetchone()
    return row_to_dict(row)


def list_licences_for_holder(conn: sqlite3.Connection, holder_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM licences WHERE holder_id = ? ORDER BY issued_at DESC",
        (holder_id,),
    ).fetchall()
    return [row_to_dict(r) for r in rows if r is not None]
