"""MCP (Model Context Protocol) server for the Open Voices Library App.

Exposes voice search, region coverage, voice sample inspection, x402 USDC
sample/licence purchasing, and licence verification tools.

Supports:
1. HTTP JSON-RPC via FastAPI at POST /mcp
2. Standalone stdio transport via: python -m app.mcp_server
"""

from __future__ import annotations

import json
import sqlite3
import sys
from typing import Any

from app.config import Settings, get_settings
from app.database import get_connection, init_db, row_to_dict
from app.licensing import get_licence, issue_licence
from app.x402 import PaymentRequirement, verify_and_record_x402_payment

PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_voices",
        "description": "Search the Open Voices catalogue by language name, ISO language code, geographic region, or free-text query.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "language": {"type": "string", "description": "Language name or ISO 639-1 code (e.g. 'Yoruba', 'sw', 'Shona')."},
                "region": {"type": "string", "description": "Region or country filter (e.g. 'West Africa', 'Kenya')."},
                "query": {"type": "string", "description": "Free-text search across name, language, dialect, style, and description."},
            },
        },
    },
    {
        "name": "list_regions",
        "description": "List geographic regions covered by the voice library, including coordinates, languages, and voice counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_voice_sample",
        "description": "Inspect a voice sample's metadata, SHA-256 hash, licence terms, and x402 USDC payment requirements.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "voice_id": {"type": "string", "description": "Voice identifier, e.g. 'ov-yor-001'."},
            },
            "required": ["voice_id"],
        },
    },
    {
        "name": "purchase_voice_licence",
        "description": "Purchase a voice sample and obtain a licence record using an x402 payment header (USDC on Base Sepolia testnet). If payment_header is omitted, returns the x402 payment requirements.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "voice_id": {"type": "string", "description": "Voice identifier to purchase."},
                "payment_header": {
                    "type": "string",
                    "description": "Base64-encoded or JSON x402 payment payload (X-PAYMENT / PAYMENT-SIGNATURE).",
                },
                "holder_id": {
                    "type": "string",
                    "description": "Optional agent or buyer identifier to record on the licence.",
                },
            },
            "required": ["voice_id"],
        },
    },
    {
        "name": "verify_licence",
        "description": "Verify an issued Open Voices licence record by licence ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "licence_id": {"type": "string", "description": "Licence identifier, e.g. 'lic_...'."},
            },
            "required": ["licence_id"],
        },
    },
]


def query_voices(
    conn: sqlite3.Connection,
    language: str | None = None,
    region: str | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if language and language.strip():
        like = f"%{language.strip().lower()}%"
        clauses.append("(LOWER(language) LIKE ? OR LOWER(language_code) = ?)")
        params.extend([like, language.strip().lower()])
    if region and region.strip():
        like = f"%{region.strip().lower()}%"
        clauses.append("(LOWER(region) LIKE ? OR LOWER(country) LIKE ? OR LOWER(city) LIKE ?)")
        params.extend([like, like, like])
    if query and query.strip():
        like = f"%{query.strip().lower()}%"
        clauses.append(
            "(LOWER(name) LIKE ? OR LOWER(language) LIKE ? OR LOWER(dialect) LIKE ? "
            "OR LOWER(style) LIKE ? OR LOWER(description) LIKE ? OR LOWER(country) LIKE ?)"
        )
        params.extend([like] * 6)

    sql = "SELECT * FROM voices"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY language ASC, name ASC"
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def query_regions(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM voices ORDER BY region, country, city").fetchall()
    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
    for r in rows:
        key = (r["region"], r["country"], r["city"])
        if key not in grouped:
            grouped[key] = {
                "region": r["region"],
                "country": r["country"],
                "city": r["city"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "languages": [],
                "voice_count": 0,
                "voice_ids": [],
            }
        g = grouped[key]
        if r["language"] not in g["languages"]:
            g["languages"].append(r["language"])
        g["voice_count"] += 1
        g["voice_ids"].append(r["id"])
    return list(grouped.values())


def _sample_requirement(voice: dict[str, Any], settings: Settings) -> PaymentRequirement:
    price = float(voice["sample_price_usdc"])
    atomic = str(int(round(price * 1_000_000)))
    return PaymentRequirement(
        resource=f"/api/v1/voices/{voice['id']}/sample/purchase",
        description=f"Open Voices sample and licence for {voice['name']} ({voice['language']})",
        amount_usdc=price,
        amount_atomic=atomic,
        network=settings.x402_network,
        network_name=settings.x402_network_name,
        asset=settings.x402_usdc_asset,
        pay_to=settings.x402_pay_to,
    )


def _call_tool(
    conn: sqlite3.Connection,
    settings: Settings,
    name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    if name == "search_voices":
        voices = query_voices(
            conn,
            language=arguments.get("language"),
            region=arguments.get("region"),
            query=arguments.get("query"),
        )
        result = [
            {
                "id": v["id"],
                "name": v["name"],
                "language": v["language"],
                "language_code": v["language_code"],
                "dialect": v["dialect"],
                "region": v["region"],
                "country": v["country"],
                "city": v["city"],
                "style": v["style"],
                "sample_price_usdc": v["sample_price_usdc"],
                "price_per_minute_usdc": v["price_per_minute_usdc"],
                "is_example_data": bool(v["is_example_data"]),
            }
            for v in voices
        ]
        return {"count": len(result), "voices": result}

    if name == "list_regions":
        regions = query_regions(conn)
        return {"count": len(regions), "regions": regions}

    if name == "get_voice_sample":
        voice_id = str(arguments.get("voice_id", "")).strip()
        row = conn.execute("SELECT * FROM voices WHERE id = ?", (voice_id,)).fetchone()
        if row is None:
            raise KeyError(f"Voice not found: {voice_id}")
        v = dict(row)
        req = _sample_requirement(v, settings)
        return {
            "voice": {
                "id": v["id"],
                "name": v["name"],
                "language": v["language"],
                "language_code": v["language_code"],
                "region": v["region"],
                "country": v["country"],
                "sample_phrase": v["sample_phrase"],
                "sample_sha256": v["sample_sha256"],
                "sample_duration_seconds": v["sample_duration_seconds"],
                "licence_terms": v["licence_terms"],
                "preview_url": f"/api/v1/voices/{v['id']}/preview",
                "is_example_data": bool(v["is_example_data"]),
            },
            "x402_payment_required": {
                "x402Version": 2,
                "accepts": [req.to_x402_accept()],
            },
        }

    if name == "purchase_voice_licence":
        voice_id = str(arguments.get("voice_id", "")).strip()
        row = conn.execute("SELECT * FROM voices WHERE id = ?", (voice_id,)).fetchone()
        if row is None:
            raise KeyError(f"Voice not found: {voice_id}")
        v = dict(row)
        req = _sample_requirement(v, settings)
        payment_header = arguments.get("payment_header")
        if not payment_header:
            return {
                "status": "payment_required",
                "http_status": 402,
                "x402": {"x402Version": 2, "accepts": [req.to_x402_accept()]},
            }
        payment = verify_and_record_x402_payment(
            conn=conn,
            settings=settings,
            raw_header=str(payment_header),
            requirement=req,
            resource_type="voice_sample",
            resource_id=v["id"],
        )
        holder = str(arguments.get("holder_id") or payment.payer_address)
        licence = issue_licence(
            conn,
            licence_type="sample",
            voice_id=v["id"],
            holder_id=holder,
            content_sha256=v["sample_sha256"],
            terms=v["licence_terms"],
            payment_ref=payment.payment_id,
            metadata={
                "via": "mcp",
                "network": payment.network,
                "tx_reference": payment.tx_reference,
                "amount_usdc": payment.amount_usdc,
            },
        )
        return {
            "status": "licensed",
            "voice_id": v["id"],
            "sample_url": f"/api/v1/voices/{v['id']}/sample?licence_id={licence['id']}",
            "sample_sha256": v["sample_sha256"],
            "payment_ref": payment.payment_id,
            "licence": licence,
        }

    if name == "verify_licence":
        licence_id = str(arguments.get("licence_id", "")).strip()
        lic = get_licence(conn, licence_id)
        if lic is None:
            return {"valid": False, "licence_id": licence_id}
        return {"valid": True, "licence": lic}

    raise ValueError(f"Unknown MCP tool: {name}")


def handle_mcp_request(
    payload: dict[str, Any],
    conn: sqlite3.Connection,
    settings: Settings,
) -> dict[str, Any] | None:
    """Process a single MCP JSON-RPC 2.0 message and return its response."""
    req_id = payload.get("id")
    method = payload.get("method", "")
    params = payload.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "open-voices-library-mcp",
                    "version": settings.app_version,
                },
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            data = _call_tool(conn, settings, tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(data, indent=2)}],
                    "structuredContent": data,
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": str(exc)}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_stdio() -> None:
    """Run the MCP server over line-delimited JSON-RPC stdin/stdout."""
    settings = get_settings()
    init_db(settings.database_path, settings.audio_storage_dir)
    conn = get_connection(settings.database_path)
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
                sys.stdout.write(json.dumps(err) + "\n")
                sys.stdout.flush()
                continue
            resp = handle_mcp_request(msg, conn, settings)
            if resp is not None:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
    finally:
        conn.close()


if __name__ == "__main__":
    run_stdio()
