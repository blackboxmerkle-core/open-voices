"""SQLite persistence and clearly labelled example seed data."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.renderer import ensure_sample_wav

# Clearly labelled example seed voices spanning African languages and regions.
EXAMPLE_VOICES: list[dict[str, Any]] = [
    {
        "id": "ov-yor-001",
        "name": "Amina (Example Voice)",
        "language": "Yoruba",
        "language_code": "yo",
        "dialect": "Lagos / Southwest",
        "region": "West Africa",
        "country": "Nigeria",
        "city": "Lagos",
        "latitude": 6.5244,
        "longitude": 3.3792,
        "gender": "Female",
        "style": "Warm narration",
        "description": "[Example Data] Consented studio-style Yoruba voice sample suitable for narration and educational scripts.",
        "sample_phrase": "E kaabo si Open Voices, ile-ikawe ohun ti o ni aabo ati ifowosowopo.",
        "licence_terms": "CC-BY-4.0-Commercial-Attribution (Example Prototype Licence)",
        "price_per_minute_usdc": 0.25,
        "sample_price_usdc": 0.50,
        "base_pitch_hz": 215.0,
    },
    {
        "id": "ov-swa-002",
        "name": "Juma (Example Voice)",
        "language": "Swahili",
        "language_code": "sw",
        "dialect": "Coastal / Kenyan",
        "region": "East Africa",
        "country": "Kenya",
        "city": "Nairobi",
        "latitude": -1.2921,
        "longitude": 36.8219,
        "gender": "Male",
        "style": "Broadcast clear",
        "description": "[Example Data] Clear East African Swahili voice for news, explainers, and community audio.",
        "sample_phrase": "Karibu Open Voices, maktaba huru ya sauti zenye idhini kamili.",
        "licence_terms": "CC-BY-4.0-Commercial-Attribution (Example Prototype Licence)",
        "price_per_minute_usdc": 0.25,
        "sample_price_usdc": 0.50,
        "base_pitch_hz": 145.0,
    },
    {
        "id": "ov-zul-003",
        "name": "Nandi (Example Voice)",
        "language": "Zulu",
        "language_code": "zu",
        "dialect": "KwaZulu-Natal",
        "region": "Southern Africa",
        "country": "South Africa",
        "city": "Durban",
        "latitude": -29.8587,
        "longitude": 31.0218,
        "gender": "Female",
        "style": "Expressive storytelling",
        "description": "[Example Data] Expressive isiZulu voice ideal for storytelling and cultural media.",
        "sample_phrase": "Siyakwamukela ku-Open Voices, umtapo wamazwi avunyelwe.",
        "licence_terms": "CC-BY-4.0-Commercial-Attribution (Example Prototype Licence)",
        "price_per_minute_usdc": 0.25,
        "sample_price_usdc": 0.50,
        "base_pitch_hz": 205.0,
    },
    {
        "id": "ov-amh-004",
        "name": "Dawit (Example Voice)",
        "language": "Amharic",
        "language_code": "am",
        "dialect": "Addis Ababa",
        "region": "Horn of Africa",
        "country": "Ethiopia",
        "city": "Addis Ababa",
        "latitude": 9.0192,
        "longitude": 38.7525,
        "gender": "Male",
        "style": "Calm documentary",
        "description": "[Example Data] Measured Amharic documentary voice sample with consented commercial rights.",
        "sample_phrase": "Enquan wede Open Voices be-selam metu.",
        "licence_terms": "CC-BY-4.0-Commercial-Attribution (Example Prototype Licence)",
        "price_per_minute_usdc": 0.25,
        "sample_price_usdc": 0.50,
        "base_pitch_hz": 152.0,
    },
    {
        "id": "ov-sna-005",
        "name": "Tendai (Example Voice)",
        "language": "Shona",
        "language_code": "sn",
        "dialect": "Zezuru / Harare",
        "region": "Southern Africa",
        "country": "Zimbabwe",
        "city": "Harare",
        "latitude": -17.8252,
        "longitude": 31.0335,
        "gender": "Male",
        "style": "Conversational warm",
        "description": "[Example Data] Natural chiShona voice sample for educational scripts and civic explainers.",
        "sample_phrase": "Mauya kuOpen Voices, raibhurari yemanzwi akabvumirwa.",
        "licence_terms": "CC-BY-4.0-Commercial-Attribution (Example Prototype Licence)",
        "price_per_minute_usdc": 0.25,
        "sample_price_usdc": 0.50,
        "base_pitch_hz": 158.0,
    },
    {
        "id": "ov-hau-006",
        "name": "Zainab (Example Voice)",
        "language": "Hausa",
        "language_code": "ha",
        "dialect": "Kano",
        "region": "West Africa",
        "country": "Nigeria",
        "city": "Kano",
        "latitude": 12.0022,
        "longitude": 8.5920,
        "gender": "Female",
        "style": "Clear instructional",
        "description": "[Example Data] Crisp Hausa instructional voice sample suitable for e-learning and audio guides.",
        "sample_phrase": "Barka da zuwa Open Voices, dakin ajiyar muryoyi masu izini.",
        "licence_terms": "CC-BY-4.0-Commercial-Attribution (Example Prototype Licence)",
        "price_per_minute_usdc": 0.25,
        "sample_price_usdc": 0.50,
        "base_pitch_hz": 220.0,
    },
    {
        "id": "ov-wol-007",
        "name": "Moussa (Example Voice)",
        "language": "Wolof",
        "language_code": "wo",
        "dialect": "Dakar",
        "region": "West Africa",
        "country": "Senegal",
        "city": "Dakar",
        "latitude": 14.7167,
        "longitude": -17.4677,
        "gender": "Male",
        "style": "Friendly narrative",
        "description": "[Example Data] Dakar Wolof voice sample for community radio and narrative content.",
        "sample_phrase": "Dalal ak jamm ci Open Voices, kurel bu am sañ-sañ.",
        "licence_terms": "CC-BY-4.0-Commercial-Attribution (Example Prototype Licence)",
        "price_per_minute_usdc": 0.25,
        "sample_price_usdc": 0.50,
        "base_pitch_hz": 148.0,
    },
    {
        "id": "ov-twi-008",
        "name": "Efua (Example Voice)",
        "language": "Twi (Akan)",
        "language_code": "tw",
        "dialect": "Asante",
        "region": "West Africa",
        "country": "Ghana",
        "city": "Accra",
        "latitude": 5.6037,
        "longitude": -0.1870,
        "gender": "Female",
        "style": "Crisp studio",
        "description": "[Example Data] Asante Twi studio voice sample for voiceovers and accessible audio.",
        "sample_phrase": "Akwaaba ba Open Voices, nne nhoma a ewo kwan.",
        "licence_terms": "CC-BY-4.0-Commercial-Attribution (Example Prototype Licence)",
        "price_per_minute_usdc": 0.25,
        "sample_price_usdc": 0.50,
        "base_pitch_hz": 210.0,
    },
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path, audio_dir: Path) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS voices (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                language TEXT NOT NULL,
                language_code TEXT NOT NULL,
                dialect TEXT NOT NULL,
                region TEXT NOT NULL,
                country TEXT NOT NULL,
                city TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                gender TEXT NOT NULL,
                style TEXT NOT NULL,
                description TEXT NOT NULL,
                sample_phrase TEXT NOT NULL,
                sample_audio_path TEXT NOT NULL,
                sample_sha256 TEXT NOT NULL,
                sample_duration_seconds REAL NOT NULL,
                licence_terms TEXT NOT NULL,
                price_per_minute_usdc REAL NOT NULL,
                sample_price_usdc REAL NOT NULL,
                base_pitch_hz REAL NOT NULL,
                is_example_data INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS minute_balances (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                voice_id TEXT NOT NULL REFERENCES voices(id) ON DELETE CASCADE,
                minutes_remaining REAL NOT NULL DEFAULT 0.0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, voice_id)
            );

            CREATE TABLE IF NOT EXISTS x402_payments (
                id TEXT PRIMARY KEY,
                resource_type TEXT NOT NULL,
                resource_id TEXT NOT NULL,
                payer_address TEXT NOT NULL,
                network TEXT NOT NULL,
                asset TEXT NOT NULL,
                amount_usdc REAL NOT NULL,
                amount_atomic TEXT NOT NULL,
                tx_reference TEXT NOT NULL,
                verify_mode TEXT NOT NULL,
                raw_payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS licences (
                id TEXT PRIMARY KEY,
                licence_type TEXT NOT NULL,
                voice_id TEXT NOT NULL REFERENCES voices(id),
                holder_id TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                terms TEXT NOT NULL,
                payment_ref TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                issued_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS renders (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id),
                voice_id TEXT NOT NULL REFERENCES voices(id),
                script_text TEXT NOT NULL,
                audio_path TEXT NOT NULL,
                content_type TEXT NOT NULL,
                duration_seconds REAL NOT NULL,
                minutes_deducted REAL NOT NULL,
                sha256_hash TEXT NOT NULL,
                renderer_name TEXT NOT NULL,
                licence_id TEXT NOT NULL REFERENCES licences(id),
                created_at TEXT NOT NULL
            );
            """
        )

        # Seed example voices idempotently
        for v in EXAMPLE_VOICES:
            wav_path, sha, dur = ensure_sample_wav(
                audio_dir=audio_dir,
                voice_id=v["id"],
                sample_phrase=v["sample_phrase"],
                language_code=v["language_code"],
                base_pitch_hz=v["base_pitch_hz"],
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO voices (
                    id, name, language, language_code, dialect, region, country, city,
                    latitude, longitude, gender, style, description, sample_phrase,
                    sample_audio_path, sample_sha256, sample_duration_seconds,
                    licence_terms, price_per_minute_usdc, sample_price_usdc,
                    base_pitch_hz, is_example_data
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    v["id"],
                    v["name"],
                    v["language"],
                    v["language_code"],
                    v["dialect"],
                    v["region"],
                    v["country"],
                    v["city"],
                    v["latitude"],
                    v["longitude"],
                    v["gender"],
                    v["style"],
                    v["description"],
                    v["sample_phrase"],
                    str(wav_path),
                    sha,
                    dur,
                    v["licence_terms"],
                    v["price_per_minute_usdc"],
                    v["sample_price_usdc"],
                    v["base_pitch_hz"],
                ),
            )
        conn.commit()
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    d = dict(row)
    if "metadata_json" in d and isinstance(d["metadata_json"], str):
        try:
            d["metadata"] = json.loads(d["metadata_json"])
        except json.JSONDecodeError:
            d["metadata"] = {}
    return d
