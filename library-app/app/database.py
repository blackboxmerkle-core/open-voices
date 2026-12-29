"""SQLite persistence and clearly labelled example seed data.

Open Voices catalogues English speech spoken with the accent of a specific
ethnic group. Each catalogue entry ("voice") is one sample set: one country,
ethnic group, gender and age group, holding three
English clips (30 s, 1 min, 3 min). Only sets that are approved, consented and
ID-verified are listed or sold.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.renderer import ensure_sample_wav

SCHEMA_VERSION = 4

# Age groups in the full catalogue model. The pilot records adults only.
AGE_GROUPS = ["child", "teen", "young-adult", "adult", "middle-age", "old"]
ADULT_AGE_GROUPS = ["young-adult", "adult", "middle-age", "old"]
GENDERS = ["female", "male"]

# Clip lengths that make up one set.
CLIP_LENGTHS = [("30s", 30.0), ("1min", 60.0), ("3min", 180.0)]

BUYOUT_LICENCE_TERMS = (
    "Open Voices buyout licence (prototype wording): a one-off payment grants the buyer "
    "the licensed use of this English accent sample set or render. No ongoing payments "
    "are due to any party. Final licence wording is pending business review."
)

RECORDING_SCRIPT_TITLE = "A Map of Voices"
AGE_GROUP_RANGES = {"child": "5–12", "teen": "13–17", "young-adult": "18–24", "adult": "25–39", "middle-age": "40–59", "old": "60+"}
ELICITATION_SCRIPT = """Hello, and welcome. My name is ______, and I’m speaking to you from ______. Today I want to leave you with a simple idea: a map of voices is also a map of people. Please sit with me for three short minutes.

I will not keep you long. I still believe we should sit and think, then speak. If I leave this seat, will the idea still live? This week I will meet three teachers who teach reading and speaking, not just listing facts.

Last afternoon, after class, we walked the long path past the market and asked a farmer about his cattle and his garden. He laughed, then answered: “The grass is short, the tomatoes are hard, and the last basket is already at the back of the car.”

I think this is the thing, though: three thick books, thirty-three thin papers, and something for their brother. They say the monthly meeting is on the third Thursday of the month. Don’t throw those things away.

The teacher from Accra parked the car near the harbour market after a hard morning. Her sister in Nairobi later wrote a short report for the board. Are we starting at four, or after?

She asked for the texts, the maps, and the lists. In six months the group wants the strengths and the facts, not excuses. The world still asks us to hold these standards.

I have five bad bags and a big tub of beans. Please leave the lid on, and don’t let the food go bad. David saved the old card for the archive.

On Friday we’ll take the slow boat down the wide mouth of the river, then join the noisy boys at the church. The cook put the full sugar in a good blue bowl. I thought the cloth was long, but it was not. The sun came up, and someone struck a drum.

Please write this down: thirteen, not thirty; fifteen hundred, not one thousand five hundred only if you prefer that style; the third of March 2016; a temperature of 36.8; 150,000 naira; 2,500 Kenyan shillings; 99.50 rand; room B12; and a ratio of 3 to 1.

Ngozi met Kwame, Wanjiku, and Thabo in Lagos, then flew to Accra, Nairobi, Harare, Kigali, Addis Ababa, and Luanda. They talked about Ouagadougou, Bloemfontein, and a small clinic in Enugu. Please say each name as you would say it at home.

Did you lock the door? You locked the door, didn’t you? Was it Monday, Tuesday, or Wednesday? I wanted the RED bag, not the blue one. Can we go now? How did they know?

Thank you for your time. Safe journey. We will talk again soon. Goodbye."""

# Pilot countries: Zambia, Zimbabwe, Botswana, Namibia; Kenya is the control.
PILOT_COUNTRIES: dict[str, dict[str, Any]] = {
    "ZM": {"country": "Zambia", "region": "Southern Africa", "city": "Lusaka", "lat": -15.3875, "lon": 28.3228, "pilot_role": "pilot"},
    "ZW": {"country": "Zimbabwe", "region": "Southern Africa", "city": "Harare", "lat": -17.8252, "lon": 31.0335, "pilot_role": "pilot"},
    "BW": {"country": "Botswana", "region": "Southern Africa", "city": "Gaborone", "lat": -24.6282, "lon": 25.9231, "pilot_role": "pilot"},
    "NA": {"country": "Namibia", "region": "Southern Africa", "city": "Windhoek", "lat": -22.5609, "lon": 17.0658, "pilot_role": "pilot"},
    "KE": {"country": "Kenya", "region": "Eastern Africa", "city": "Nairobi", "lat": -1.2921, "lon": 36.8219, "pilot_role": "control"},
}

# (iso, ethnic group as listed in african-ethnic-groups-full.csv, ethnic-group slug, gender, age group, status)
# status: approved | pending_review | rejected
_SEED_ROWS: list[tuple[str, str, str, str, str, str]] = [
    ("ZM", "Bemba", "bemba", "female", "adult", "approved"),
    ("ZM", "Bemba", "bemba", "male", "adult", "approved"),
    ("ZM", "Tonga, Zambezi", "tonga", "female", "middle-age", "approved"),
    ("ZM", "Tonga, Zambezi", "tonga", "male", "young-adult", "approved"),
    ("ZM", "Lozi", "lozi", "female", "old", "approved"),
    ("ZM", "Lozi", "lozi", "male", "adult", "pending_review"),
    ("ZW", "Shona-Zezuru", "shona", "female", "young-adult", "approved"),
    ("ZW", "Shona-Zezuru", "shona", "male", "adult", "approved"),
    ("ZW", "Ndebele, Tabele", "ndebele", "female", "adult", "approved"),
    ("ZW", "Ndebele, Tabele", "ndebele", "male", "middle-age", "approved"),
    ("BW", "Tswana-Ngwato", "tswana", "female", "adult", "approved"),
    ("BW", "Tswana-Ngwato", "tswana", "male", "old", "approved"),
    ("BW", "Kalanga", "kalanga", "female", "middle-age", "approved"),
    ("BW", "Kalanga", "kalanga", "male", "young-adult", "approved"),
    ("NA", "Kwanyama, Oshiwambo", "kwanyama", "female", "adult", "approved"),
    ("NA", "Kwanyama, Oshiwambo", "kwanyama", "male", "young-adult", "approved"),
    ("NA", "Herero", "herero", "female", "old", "approved"),
    ("NA", "Herero", "herero", "male", "adult", "approved"),
    ("NA", "Nama, Khoekhoe", "nama", "female", "middle-age", "approved"),
    ("NA", "Nama, Khoekhoe", "nama", "male", "adult", "rejected"),
    ("KE", "Kikuyu", "kikuyu", "female", "adult", "approved"),
    ("KE", "Kikuyu", "kikuyu", "male", "young-adult", "approved"),
    ("KE", "Luo", "luo", "female", "middle-age", "approved"),
    ("KE", "Luo", "luo", "male", "old", "approved"),
]

SEED_DATE = "20261229"


def _build_example_sets() -> list[dict[str, Any]]:
    sets: list[dict[str, Any]] = []
    counters: dict[str, int] = {}
    for iso, group, slug, gender, age, status in _SEED_ROWS:
        c = PILOT_COUNTRIES[iso]
        sex = "f" if gender == "female" else "m"
        counters[iso] = counters.get(iso, 0) + 1
        seq = f"{counters[iso]:03d}"
        city_slug = c["city"].lower()
        tag = f"en-{iso}-x-{slug}-{sex}-{age}-{city_slug}"
        sample_id = f"{tag}-{SEED_DATE}-{seq}"
        approved = status == "approved"
        age_label = age.replace("-", " ")
        sets.append(
            {
                "id": sample_id,
                "sample_id": sample_id,
                "name": f"{group} English, {gender}, {age_label} ({c['country']})",
                "spoken_language": "English",
                "spoken_language_iso639_3": "eng",
                "bcp47": f"en-{iso}",
                "bcp47_private_use": tag,
                "country": c["country"],
                "country_iso3166": iso,
                "region": c["region"],
                "pilot_role": c["pilot_role"],
                "ethnic_group": group,
                "gender": gender,
                "age_group": age,
                "city": c["city"],
                "latitude": c["lat"],
                "longitude": c["lon"],
                "licence_terms": BUYOUT_LICENCE_TERMS,
                "price_per_minute_usdc": 0.25,
                "sample_price_usdc": 0.50,
                "base_pitch_hz": 210.0 if gender == "female" else 125.0,
                "consent_status": "recorded" if status != "rejected" else "recorded",
                "id_verification_status": "verified" if approved else ("pending" if status == "pending_review" else "verified"),
                "approval_status": status,
                "provenance": {
                    "example_data": True,
                    "source": "Prototype seed data; no real speaker recorded",
                    "ethnic_group_source": "african-ethnic-groups-full.csv (project research)",
                    "recording_method": "Mobile field recorder app with ID verification (planned)",
                    "consent_id": f"example-consent-{iso.lower()}-{seq}",
                    "consent_model": "Buyout",
                    "jurisdiction": "United Kingdom (UK GDPR)",
                    "pilot_role": c["pilot_role"],
                    "review": status,
                },
            }
        )
    return sets


EXAMPLE_SAMPLE_SETS: list[dict[str, Any]] = _build_example_sets()

# SQL condition: a set is listable/sellable only when approved, consented and ID-verified.
LISTABLE_SQL = (
    "approval_status = 'approved' AND consent_status = 'recorded' "
    "AND id_verification_status = 'verified'"
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    password_hash TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS voices (
    id TEXT PRIMARY KEY,
    sample_id TEXT NOT NULL,
    name TEXT NOT NULL,
    spoken_language TEXT NOT NULL DEFAULT 'English',
    spoken_language_iso639_3 TEXT NOT NULL DEFAULT 'eng',
    bcp47 TEXT NOT NULL,
    bcp47_private_use TEXT NOT NULL,
    country TEXT NOT NULL,
    country_iso3166 TEXT NOT NULL,
    region TEXT NOT NULL,
    pilot_role TEXT NOT NULL,
    ethnic_group TEXT NOT NULL,
    gender TEXT NOT NULL,
    age_group TEXT NOT NULL,
    city TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    sample_audio_path TEXT NOT NULL,
    sample_sha256 TEXT NOT NULL,
    sample_duration_seconds REAL NOT NULL,
    licence_terms TEXT NOT NULL,
    price_per_minute_usdc REAL NOT NULL,
    sample_price_usdc REAL NOT NULL,
    base_pitch_hz REAL NOT NULL,
    consent_status TEXT NOT NULL,
    id_verification_status TEXT NOT NULL,
    approval_status TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    is_example_data INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS clips (
    id TEXT PRIMARY KEY,
    voice_id TEXT NOT NULL REFERENCES voices(id) ON DELETE CASCADE,
    clip_length TEXT NOT NULL,
    target_duration_seconds REAL NOT NULL,
    audio_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    duration_seconds REAL NOT NULL,
    UNIQUE (voice_id, clip_length)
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

CREATE TABLE IF NOT EXISTS recording_scripts (id INTEGER PRIMARY KEY CHECK (id = 1), title TEXT NOT NULL, text TEXT NOT NULL);
"""


def get_recording_script(conn: sqlite3.Connection) -> dict:
    row = conn.execute("SELECT title, text FROM recording_scripts WHERE id = 1").fetchone()
    return {"title": row["title"], "text": row["text"]}
def _migrate_if_needed(conn: sqlite3.Connection) -> None:
    """Drop the pre-realignment prototype catalogue (generic example voices).

    The old schema stored African-language example voices. Prototype catalogue,
    licence, render and minute rows tied to those voices are discarded; user
    accounts and sessions are kept.
    """
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    cols = {r[1] for r in conn.execute("PRAGMA table_info(voices)").fetchall()}
    if cols and "ethnic_group" not in cols:
        conn.execute("PRAGMA foreign_keys = OFF;")
        for table in ("renders", "licences", "minute_balances", "clips", "voices"):
            conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.commit()
        conn.execute("PRAGMA foreign_keys = ON;")
    # Remove the speaker's first-language and deprecated fields while keeping existing sets,
    # licences, balances and renders.
    for col in ("first_language", "first_language_iso639_3", "description", "sample_phrase", "elicitation_script"):
        current = {r[1] for r in conn.execute("PRAGMA table_info(voices)").fetchall()}
        if col in current:
            conn.execute(f"ALTER TABLE voices DROP COLUMN {col}")
    if cols:
        conn.execute("UPDATE voices SET name = substr(name, 11) WHERE substr(name, 1, 10) = '[Example] '")
    user_cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if user_cols and "password_hash" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
    conn.commit()


def init_db(db_path: Path, audio_dir: Path) -> None:
    conn = get_connection(db_path)
    try:
        _migrate_if_needed(conn)
        conn.executescript(SCHEMA_SQL)
        conn.execute("INSERT OR REPLACE INTO recording_scripts (id, title, text) VALUES (1, ?, ?)", (RECORDING_SCRIPT_TITLE, ELICITATION_SCRIPT))
        conn.commit()

        for v in EXAMPLE_SAMPLE_SETS:
            clip_rows = []
            for clip_length, target in CLIP_LENGTHS:
                clip_id = f"{v['id']}-{clip_length}"
                wav_path, sha, dur = ensure_sample_wav(
                    audio_dir=audio_dir,
                    voice_id=clip_id,
                    sample_phrase=ELICITATION_SCRIPT,
                    language_code="eng",
                    base_pitch_hz=v["base_pitch_hz"],
                )
                clip_rows.append((clip_id, v["id"], clip_length, target, str(wav_path), sha, dur))
            preview = clip_rows[0]
            conn.execute(
                """
                INSERT OR IGNORE INTO voices (
                    id, sample_id, name, spoken_language, spoken_language_iso639_3, bcp47, bcp47_private_use,
                    country, country_iso3166, region, pilot_role, ethnic_group, gender, age_group, city, latitude, longitude,
                    sample_audio_path, sample_sha256,
                    sample_duration_seconds, licence_terms, price_per_minute_usdc, sample_price_usdc,
                    base_pitch_hz, consent_status, id_verification_status, approval_status,
                    provenance_json, is_example_data
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    v["id"], v["sample_id"], v["name"], v["spoken_language"], v["spoken_language_iso639_3"],
                    v["bcp47"], v["bcp47_private_use"], v["country"], v["country_iso3166"], v["region"],
                    v["pilot_role"], v["ethnic_group"],
                    v["gender"], v["age_group"], v["city"], v["latitude"], v["longitude"], preview[4], preview[5], preview[6],
                    v["licence_terms"], v["price_per_minute_usdc"], v["sample_price_usdc"], v["base_pitch_hz"],
                    v["consent_status"], v["id_verification_status"], v["approval_status"],
                    json.dumps(v["provenance"]),
                ),
            )
            for row in clip_rows:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO clips (
                        id, voice_id, clip_length, target_duration_seconds, audio_path, sha256, duration_seconds
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    row,
                )
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.commit()
    finally:
        conn.close()


def get_listable_voice(conn: sqlite3.Connection, voice_id: str) -> dict[str, Any] | None:
    """Return a voice only if it is approved, consented and ID-verified."""
    row = conn.execute(
        f"SELECT * FROM voices WHERE id = ? AND {LISTABLE_SQL}", (voice_id,)
    ).fetchone()
    return row_to_dict(row)


def get_clips(conn: sqlite3.Connection, voice_id: str) -> list[dict[str, Any]]:
    order = "CASE clip_length WHEN '30s' THEN 1 WHEN '1min' THEN 2 ELSE 3 END"
    rows = conn.execute(
        f"SELECT * FROM clips WHERE voice_id = ? ORDER BY {order}", (voice_id,)
    ).fetchall()
    return [
        {
            "clip_length": r["clip_length"],
            "target_duration_seconds": r["target_duration_seconds"],
            "sha256": r["sha256"],
            "preview_url": f"/api/v1/voices/{voice_id}/clips/{r['clip_length']}/preview",
        }
        for r in rows
    ]


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    d = dict(row)
    if "metadata_json" in d and isinstance(d["metadata_json"], str):
        try:
            d["metadata"] = json.loads(d["metadata_json"])
        except json.JSONDecodeError:
            d["metadata"] = {}
    if "provenance_json" in d and isinstance(d["provenance_json"], str):
        try:
            d["provenance"] = json.loads(d["provenance_json"])
        except json.JSONDecodeError:
            d["provenance"] = {}
    return d
