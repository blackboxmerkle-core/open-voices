"""MCP (Model Context Protocol) server for the Open Voices Library App.

Exposes search over approved English accent sample sets (by the speaker's first
language, country, ethnic group, gender and age group), country coverage,
sample set inspection, x402 USDC buyout licence purchasing, and licence verification.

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
from app.database import LISTABLE_SQL, get_clips, get_connection, get_listable_voice, init_db, row_to_dict
from app.licensing import get_licence, issue_licence
from app.x402 import PaymentRequirement, verify_and_record_x402_payment

PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_voices",
        "description": (
            "Search approved Open Voices sample sets of English spoken with a specific ethnic group's accent. "
            "'language' filters by the speaker's first language (name or ISO 639-3 code). Also filter by country, "
            "ethnic group, gender, age group, or free text."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "language": {"type": "string", "description": "Speaker's first language, name or ISO 639-3 code (e.g. 'Bemba', 'bem', 'kik')."},
                "country": {"type": "string", "description": "Country name or ISO 3166-1 alpha-2 code (e.g. 'Zambia', 'ZM')."},
                "ethnic_group": {"type": "string", "description": "Ethnic group (e.g. 'Bemba', 'Shona-Zezuru', 'Kikuyu')."},
                "gender": {"type": "string", "enum": ["female", "male"], "description": "Speaker gender."},
                "age_group": {"type": "string", "enum": ["child", "teen", "young-adult", "adult", "middle-age", "old"], "description": "Speaker age group."},
                "query": {"type": "string", "description": "Free-text search across sample ID, BCP 47 tag, ethnic group, first language, country and description."},
            },
        },
    },
    {
        "name": "list_regions",
        "description": "List catalogue coverage by country and region: coordinates, pilot role, ethnic groups, speakers' first languages and approved set counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_voice_sample",
        "description": "Inspect an approved sample set: ethnic-group English accent metadata, its 30 s / 1 min / 3 min clips, SHA-256 hashes, buyout licence terms, and x402 USDC payment requirements.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "voice_id": {"type": "string", "description": "Sample set ID, e.g. 'en-ZM-x-bemba-f-adult-lusaka-20261229-001'."},
            },
            "required": ["voice_id"],
        },
    },
    {
        "name": "purchase_voice_licence",
        "description": "Buy a buyout licence for an approved English accent sample set using an x402 payment header (USDC on Base Sepolia testnet). If payment_header is omitted, returns the x402 payment requirements.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "voice_id": {"type": "string", "description": "Sample set ID to license."},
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


def _norm(value: str | None) -> str | None:
    if value is None:
        return None
    v = value.strip().lower()
    return v or None


def query_voices(
    conn: sqlite3.Connection,
    language: str | None = None,
    country: str | None = None,
    ethnic_group: str | None = None,
    gender: str | None = None,
    age_group: str | None = None,
    query: str | None = None,
    region: str | None = None,
) -> list[dict[str, Any]]:
    """Search listable (approved, consented, ID-verified) sample sets.

    `language` matches the speaker's first language. `region` is kept as an alias
    that matches the UN region or the country.
    """
    clauses: list[str] = [LISTABLE_SQL]
    params: list[Any] = []
    language = _norm(language)
    if language:
        clauses.append("(LOWER(first_language) LIKE ? OR LOWER(first_language_iso639_3) = ?)")
        params.extend([f"%{language}%", language])
    country = _norm(country)
    if country:
        clauses.append("(LOWER(country) LIKE ? OR LOWER(country_iso3166) = ?)")
        params.extend([f"%{country}%", country])
    ethnic_group = _norm(ethnic_group)
    if ethnic_group:
        clauses.append("LOWER(ethnic_group) LIKE ?")
        params.append(f"%{ethnic_group}%")
    gender = _norm(gender)
    if gender:
        g = {"f": "female", "m": "male"}.get(gender, gender)
        clauses.append("LOWER(gender) = ?")
        params.append(g)
    age_group = _norm(age_group)
    if age_group:
        clauses.append("REPLACE(LOWER(age_group), ' ', '-') = ?")
        params.append(age_group.replace(" ", "-"))
    region = _norm(region)
    if region:
        clauses.append("(LOWER(region) LIKE ? OR LOWER(country) LIKE ?)")
        params.extend([f"%{region}%", f"%{region}%"])
    query = _norm(query)
    if query:
        like = f"%{query}%"
        clauses.append(
            "(LOWER(name) LIKE ? OR LOWER(sample_id) LIKE ? OR LOWER(bcp47_private_use) LIKE ? "
            "OR LOWER(ethnic_group) LIKE ? OR LOWER(first_language) LIKE ? OR LOWER(country) LIKE ? "
            "OR LOWER(description) LIKE ?)"
        )
        params.extend([like] * 7)

    sql = "SELECT * FROM voices WHERE " + " AND ".join(clauses)
    sql += " ORDER BY country ASC, ethnic_group ASC, gender ASC, age_group ASC"
    rows = conn.execute(sql, params).fetchall()
    return [row_to_dict(r) for r in rows]


def query_regions(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Coverage by country (one marker per country) for listable sets."""
    rows = conn.execute(
        f"SELECT * FROM voices WHERE {LISTABLE_SQL} ORDER BY region, country, ethnic_group"
    ).fetchall()
    grouped: dict[str, dict[str, Any]] = {}
    for r in rows:
        key = r["country_iso3166"]
        if key not in grouped:
            grouped[key] = {
                "country": r["country"],
                "country_iso3166": key,
                "region": r["region"],
                "pilot_role": r["pilot_role"],
                "city": r["city"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "ethnic_groups": [],
                "first_languages": [],
                "set_count": 0,
                "voice_ids": [],
            }
        g = grouped[key]
        if r["ethnic_group"] not in g["ethnic_groups"]:
            g["ethnic_groups"].append(r["ethnic_group"])
        if r["first_language"] not in g["first_languages"]:
            g["first_languages"].append(r["first_language"])
        g["set_count"] += 1
        g["voice_ids"].append(r["id"])
    return list(grouped.values())


def voice_summary(v: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": v["id"],
        "sample_id": v["sample_id"],
        "name": v["name"],
        "spoken_language": v["spoken_language"],
        "bcp47": v["bcp47"],
        "bcp47_private_use": v["bcp47_private_use"],
        "country": v["country"],
        "country_iso3166": v["country_iso3166"],
        "region": v["region"],
        "pilot_role": v["pilot_role"],
        "ethnic_group": v["ethnic_group"],
        "first_language": v["first_language"],
        "first_language_iso639_3": v["first_language_iso639_3"],
        "gender": v["gender"],
        "age_group": v["age_group"],
        "approval_status": v["approval_status"],
        "sample_price_usdc": v["sample_price_usdc"],
        "price_per_minute_usdc": v["price_per_minute_usdc"],
        "licence_type": "buyout",
        "is_example_data": bool(v["is_example_data"]),
    }


def _sample_requirement(voice: dict[str, Any], settings: Settings) -> PaymentRequirement:
    price = float(voice["sample_price_usdc"])
    atomic = str(int(round(price * 1_000_000)))
    return PaymentRequirement(
        resource=f"/api/v1/voices/{voice['id']}/sample/purchase",
        description=f"Open Voices sample and licence for {voice['name']} ({voice['ethnic_group']} English, {voice['country']})",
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
            country=arguments.get("country"),
            ethnic_group=arguments.get("ethnic_group"),
            gender=arguments.get("gender"),
            age_group=arguments.get("age_group"),
            query=arguments.get("query"),
            region=arguments.get("region"),
        )
        result = [voice_summary(v) for v in voices]
        return {"count": len(result), "voices": result}

    if name == "list_regions":
        regions = query_regions(conn)
        return {"count": len(regions), "regions": regions}

    if name == "get_voice_sample":
        voice_id = str(arguments.get("voice_id", "")).strip()
        v = get_listable_voice(conn, voice_id)
        if v is None:
            raise KeyError(f"Sample set not found or not approved: {voice_id}")
        req = _sample_requirement(v, settings)
        detail = voice_summary(v)
        detail.update(
            {
                "sample_phrase": v["sample_phrase"],
                "elicitation_script": v["elicitation_script"],
                "sample_sha256": v["sample_sha256"],
                "clips": get_clips(conn, v["id"]),
                "consent_status": v["consent_status"],
                "id_verification_status": v["id_verification_status"],
                "provenance": v.get("provenance", {}),
                "licence_terms": v["licence_terms"],
                "preview_url": f"/api/v1/voices/{v['id']}/preview",
            }
        )
        return {
            "voice": detail,
            "x402_payment_required": {
                "x402Version": 2,
                "accepts": [req.to_x402_accept()],
            },
        }

    if name == "purchase_voice_licence":
        voice_id = str(arguments.get("voice_id", "")).strip()
        v = get_listable_voice(conn, voice_id)
        if v is None:
            raise KeyError(f"Sample set not found or not approved: {voice_id}")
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
                "sample_id": v["sample_id"],
                "licence_model": "buyout",
            },
        )
        return {
            "status": "licensed",
            "voice_id": v["id"],
            "sample_id": v["sample_id"],
            "clips": get_clips(conn, v["id"]),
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
