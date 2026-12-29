"""End-to-end tests for the standalone Open Voices Library App prototype."""

from __future__ import annotations

import base64
import re
import json
import sqlite3

PILOT = {"Zambia", "Zimbabwe", "Botswana", "Namibia", "Kenya"}
ADULT_AGE_GROUPS = {"young-adult", "adult", "middle-age", "old"}


def _make_x402_header(amount_atomic: str, pay_to: str = "0x000000000000000000000000000000000000dEaD") -> str:
    payload = {
        "x402Version": 2,
        "scheme": "exact",
        "network": "eip155:84532",
        "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
        "payTo": pay_to,
        "amount": amount_atomic,
        "payer": "0x1111111111111111111111111111111111111111",
        "txHash": "0xtest_base_sepolia_tx_hash_001",
    }
    return base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")


def _first_voice(client, **params) -> dict:
    voices = client.get("/api/v1/voices", params=params).json()
    assert voices, f"no voices for {params}"
    return voices[0]


def test_health_and_homepage(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["standalone"] is True

    home = client.get("/")
    assert home.status_code == 200
    assert "Open Voices" in home.text
    assert "Trending" in home.text
    assert "Standalone Prototype" not in home.text
    assert "Consent:" not in home.text
    assert "recording-script" not in home.text
    assert "email-login-input" not in home.text
    assert "minutes-section" not in home.text
    assert "studio-section" not in home.text
    assert "Recent Studio Renders" not in home.text
    assert "agent-access" not in home.text
    assert "/signin" in home.text
    assert "/docs/library" in home.text
    assert "/purchase" in home.text
    assert "/dashboard" in home.text
    for removed in ("Test x402", "test402Challenge", "x402-inspector", "Payment Challenge Inspector"):
        assert removed not in home.text


def test_catalogue_is_english_ethnic_accent_sets_for_pilot_countries(client):
    voices = client.get("/api/v1/voices").json()
    assert len(voices) >= 20
    assert {v["country"] for v in voices} == PILOT
    for v in voices:
        assert v["is_example_data"] is True
        assert not v["name"].startswith("[Example]")
        assert v["age_range"]
        assert "sample_phrase" not in v and "description" not in v
        assert v["spoken_language"] == "English"
        assert v["spoken_language_iso639_3"] == "eng"
        assert v["bcp47"] == f"en-{v['country_iso3166']}"
        assert v["bcp47_private_use"].startswith(f"en-{v['country_iso3166']}-x-")
        assert v["sample_id"].startswith(v["bcp47_private_use"])
        assert v["age_group"] in ADULT_AGE_GROUPS
        assert v["gender"] in {"female", "male"}
        assert v["approval_status"] == "approved"
        assert v["licence_type"] == "buyout"
        assert "buyout" in v["licence_terms"].lower()
        assert "royalt" not in json.dumps(v).lower()
        assert [c["clip_length"] for c in v["clips"]] == ["30s", "1min", "3min"]
        assert [c["target_duration_seconds"] for c in v["clips"]] == [30.0, 60.0, 180.0]
    
    assert client.get("/docs/library").status_code == 200
    script_page = client.get("/docs/recording-script")
    assert script_page.status_code == 200
    assert "A Map of Voices" in script_page.text
    
    # Both genders are represented in every pilot country
    for country in PILOT:
        genders = {v["gender"] for v in voices if v["country"] == country}
        assert genders == {"female", "male"}, country
    kenya = [v for v in voices if v["country"] == "Kenya"]
    assert all(v["pilot_role"] == "control" for v in kenya)


def test_search_filters_ethnic_group_gender_age_country(client):
    bemba = client.get("/api/v1/voices", params={"ethnic_group": "Bemba"}).json()
    assert len(bemba) == 2
    assert all(v["ethnic_group"] == "Bemba" for v in bemba)
    kik = client.get("/api/v1/voices", params={"ethnic_group": "Kikuyu"}).json()
    assert len(kik) == 2
    assert all(v["country"] == "Kenya" for v in kik)

    zm = client.get("/api/v1/voices", params={"country": "ZM"}).json()
    assert zm and all(v["country"] == "Zambia" for v in zm)
    zw = client.get("/api/v1/voices", params={"country": "Zimbabwe"}).json()
    assert zw and all(v["country_iso3166"] == "ZW" for v in zw)

    ndebele = client.get("/api/v1/voices", params={"ethnic_group": "Ndebele"}).json()
    assert len(ndebele) == 2

    female_old = client.get("/api/v1/voices", params={"gender": "female", "age_group": "old"}).json()
    assert female_old
    assert all(v["gender"] == "female" and v["age_group"] == "old" for v in female_old)

    combo = client.get(
        "/api/v1/voices",
        params={"ethnic_group": "Herero", "gender": "male", "age_group": "adult", "country": "Namibia"},
    ).json()
    assert len(combo) == 1
    assert combo[0]["ethnic_group"] == "Herero"


def test_only_four_filters_and_no_first_language(client, tmp_path):
    expected = ["ethnic_group", "gender", "age_group", "country"]
    spec = client.get("/openapi.json").json()
    params = spec["paths"]["/api/v1/voices"]["get"]["parameters"]
    assert [p["name"] for p in params] == expected

    home = client.get("/").text
    grid = home.split('<div class="filter-grid">', 1)[1].split("resetVoiceFilters()", 1)[0]
    assert re.findall(r'<label for="([^"]+)"', grid) == [
        "search-ethnic", "search-gender", "search-age", "search-country"
    ]
    assert "search-language" not in home and "search-q" not in home

    for name in ("language", "q", "region"):
        assert client.get("/api/v1/voices", params={name: "Bemba"}).status_code == 422
    for v in client.get("/api/v1/voices").json():
        assert "first_language" not in v and "first_language_iso639_3" not in v
    for reg in client.get("/api/v1/regions").json():
        assert "first_languages" not in reg

    db = sqlite3.connect(tmp_path / "test_library.db")
    cols = {r[1] for r in db.execute("PRAGMA table_info(voices)")}
    db.close()
    assert not {"first_language", "first_language_iso639_3"} & cols


def test_only_approved_sets_are_listed_or_sold(client, tmp_path):
    db = sqlite3.connect(tmp_path / "test_library.db")
    hidden = db.execute(
        "SELECT id, approval_status FROM voices WHERE approval_status != 'approved'"
    ).fetchall()
    db.close()
    assert {row[1] for row in hidden} == {"pending_review", "rejected"}

    listed = {v["id"] for v in client.get("/api/v1/voices").json()}
    for voice_id, _ in hidden:
        assert voice_id not in listed
        assert client.get(f"/api/v1/voices/{voice_id}").status_code == 404
        assert client.get(f"/api/v1/voices/{voice_id}/preview").status_code == 404
        assert client.get(f"/api/v1/voices/{voice_id}/clips/30s/preview").status_code == 404
        assert client.post(f"/api/v1/voices/{voice_id}/sample/purchase").status_code == 404
        client.post("/api/v1/auth/register", json={"email": "buyer@example.org", "password": "TestPassword123!"})
        r = client.post(f"/api/v1/voices/{voice_id}/minutes/purchase", json={"minutes": 1})
        assert r.status_code == 404
        mcp = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                  "params": {"name": "get_voice_sample", "arguments": {"voice_id": voice_id}}},
        ).json()
        assert mcp["result"]["isError"] is True


def test_trending_dashboard(client):
    assert client.get("/api/v1/trending").json() == []
    
    login = client.post("/api/v1/auth/register", json={"email": "user@example.org", "password": "TestPassword123!"})
    token = login.json()["session_token"]
    voice = _first_voice(client, ethnic_group="Bemba")
    
    client.post(f"/api/v1/voices/{voice['id']}/minutes/purchase", json={"minutes": 1.0})
    client.post(
        "/api/v1/renders",
        headers={"Authorization": f"Bearer {token}"},
        json={"voice_id": voice['id'], "script_text": "test"},
    )
    
    trending = client.get("/api/v1/trending").json()
    assert len(trending) > 0
    assert trending[0]["ethnic_group"] == "Bemba"


def test_regions_map_coverage_by_country(client):
    regions = client.get("/api/v1/regions").json()
    assert {r["country"] for r in regions} == PILOT
    for reg in regions:
        assert "latitude" in reg and "longitude" in reg
        assert reg["set_count"] >= 1
        assert reg["ethnic_groups"]
        assert reg["region"] in {"Southern Africa", "Eastern Africa"}


def test_clip_and_preview_audio(client):
    v = _first_voice(client, ethnic_group="Bemba")
    prev = client.get(v["preview_url"])
    assert prev.status_code == 200
    assert prev.headers["content-type"].startswith("audio/wav")
    assert prev.content[:4] == b"RIFF"
    for clip in v["clips"]:
        c = client.get(clip["preview_url"])
        assert c.status_code == 200
        assert c.content[:4] == b"RIFF"
    assert client.get(f"/api/v1/voices/{v['id']}/clips/5min/preview").status_code == 404


def test_auth_and_session(client):
    # Registration
    assert client.post("/api/v1/auth/register", json={"email": "new@ex.com", "password": "123"}).status_code == 422
    assert client.post("/api/v1/auth/register", json={"email": "new@ex.com", "password": "TestPass123!"}).status_code == 201
    assert client.post("/api/v1/auth/register", json={"email": "new@ex.com", "password": "TestPass123!"}).status_code == 409
    
    # Login
    assert client.post("/api/v1/auth/login", json={"email": "new@ex.com", "password": "Wrong"}).status_code == 401
    login = client.post("/api/v1/auth/login", json={"email": "new@ex.com", "password": "TestPass123!"})
    assert login.status_code == 200
    
    # Me (authenticated via session cookie and Bearer token)
    me_resp = client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "new@ex.com"
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {login.json()['session_token']}"})
    assert me.status_code == 200
    assert "id" in me.json() and "email" in me.json()
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/auth/me").status_code == 401

    # Secure Cookie
    resp = client.post("/api/v1/auth/login", json={"email": "new@ex.com", "password": "TestPass123!"}, headers={"X-Forwarded-Proto": "https"})
    assert "Secure" in resp.headers.get("Set-Cookie", "")

def test_passwordless_user_cannot_claim(client, tmp_path):
    # Assume user exists with NULL password_hash
    client.post("/api/v1/auth/register", json={"email": "old@ex.com", "password": "TestPass123!"})
    # Simulate passwordless state
    import sqlite3
    db = sqlite3.connect(tmp_path / "test_library.db")
    db.execute("UPDATE users SET password_hash=NULL WHERE email='old@ex.com'")
    db.commit()
    db.close()
    assert client.post("/api/v1/auth/login", json={"email": "old@ex.com", "password": "TestPass123!"}).status_code == 401
    assert client.post("/api/v1/auth/register", json={"email": "old@ex.com", "password": "TestPass123!"}).status_code == 409

def test_signin_redirects_and_sanitization(client):
    r = client.get("/signin?next=https://evil.com")
    assert r.status_code == 200
    assert "/dashboard" in r.text and "https://evil.com" not in r.text and "//evil.com" not in r.text
    
    assert client.get("/dashboard", follow_redirects=False).status_code == 302
    assert client.get("/purchase?voice=1", follow_redirects=False).status_code == 302

def test_authenticated_access(client):
    client.post("/api/v1/auth/register", json={"email": "user@ex.com", "password": "TestPass123!"})
    client.post("/api/v1/auth/login", json={"email": "user@ex.com", "password": "TestPass123!"})
    for path in ["/dashboard", "/purchase?voice=1"]:
        r = client.get(path)
        assert r.status_code == 200
        assert any(x in r.text for x in ["Script Render Studio", "Account Library", "Prototype Checkout"])

def test_docs_layout(client):
    for path in ["/docs/library", "/docs/recording-script"]:
        r = client.get(path)
        assert r.status_code == 200
        assert ".docs-sidebar" in r.text
        for topic in ["API", "Agent Integration", "MCP", "Recording Script"]:
            assert topic in r.text


def test_buy_minutes_and_render_english_script_with_licence(client):
    login = client.post("/api/v1/auth/register", json={"email": "producer@example.org", "password": "TestPassword123!"})
    assert login.status_code == 201
    voice = _first_voice(client, ethnic_group="Shona-Zezuru")
    voice_id = voice["id"]

    no_bal = client.post(
        "/api/v1/renders",
        json={"voice_id": voice_id, "script_text": "Hello, and welcome to a map of voices."},
    )
    assert no_bal.status_code == 402

    buy = client.post(f"/api/v1/voices/{voice_id}/minutes/purchase", json={"minutes": 5.0})
    assert buy.status_code == 200
    assert buy.json()["minutes_remaining"] == 5.0

    bals = client.get("/api/v1/minutes").json()
    assert len(bals) == 1
    assert bals[0]["voice_id"] == voice_id
    assert bals[0]["ethnic_group"] == voice["ethnic_group"]

    rnd = client.post(
        "/api/v1/renders",
        json={"voice_id": voice_id, "script_text": "Hello, and welcome to a map of voices."},
    )
    assert rnd.status_code == 200
    rdata = rnd.json()
    assert rdata["voice_id"] == voice_id
    assert rdata["rendered_language"] == "en"
    assert rdata["accent"] == f"{voice['ethnic_group']} English ({voice['country']})"
    assert rdata["duration_seconds"] >= 2.0
    assert rdata["minutes_deducted"] > 0
    assert rdata["minutes_remaining"] < 5.0
    assert rdata["licence"]["licence_type"] == "render"
    assert rdata["licence"]["content_sha256"] == rdata["sha256_hash"]
    assert rdata["licence"]["metadata"]["licence_model"] == "buyout"

    audio = client.get(rdata["audio_url"])
    assert audio.status_code == 200
    assert audio.content[:4] == b"RIFF"

    lic = client.get(f"/api/v1/licences/{rdata['licence']['id']}")
    assert lic.status_code == 200
    assert lic.json()["voice_id"] == voice_id
    renders = client.get("/api/v1/renders").json()
    assert renders[0]["accent"] == rdata["accent"]


def test_x402_payment_required_and_sample_purchase(client):
    voice_id = _first_voice(client, ethnic_group="Luo")["id"]

    r402 = client.post(f"/api/v1/voices/{voice_id}/sample/purchase")
    assert r402.status_code == 402
    assert "PAYMENT-REQUIRED" in r402.headers
    body = r402.json()
    assert body["x402Version"] == 2
    accept = body["accepts"][0]
    assert accept["scheme"] == "exact"
    assert accept["network"] == "eip155:84532"
    assert accept["asset"] == "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
    assert int(accept["maxAmountRequired"]) == 500000  # 0.50 USDC

    dl402 = client.get(f"/api/v1/voices/{voice_id}/sample")
    assert dl402.status_code == 402

    paid = client.post(
        f"/api/v1/voices/{voice_id}/sample/purchase",
        headers={"X-PAYMENT": _make_x402_header("500000")},
    )
    assert paid.status_code == 200
    assert "PAYMENT-RESPONSE" in paid.headers
    pdata = paid.json()
    assert pdata["voice_id"] == voice_id
    assert pdata["sample_id"] == voice_id
    assert len(pdata["clips"]) == 3
    assert pdata["licence"]["licence_type"] == "sample"
    assert "buyout" in pdata["licence"]["terms"].lower()

    sample_wav = client.get(pdata["sample_url"])
    assert sample_wav.status_code == 200
    assert sample_wav.content[:4] == b"RIFF"

    client.post("/api/v1/auth/register", json={"email": "x402user@example.org", "password": "TestPassword123!"})
    m402 = client.post(
        f"/api/v1/voices/{voice_id}/minutes/purchase",
        json={"minutes": 2.0, "checkout_mode": "x402"},
    )
    assert m402.status_code == 402
    mpaid = client.post(
        f"/api/v1/voices/{voice_id}/minutes/purchase",
        json={"minutes": 2.0, "checkout_mode": "x402"},
        headers={"X-PAYMENT": _make_x402_header("500000")},
    )
    assert mpaid.status_code == 200
    assert mpaid.json()["minutes_remaining"] == 2.0


def _mcp(client, id_, name, arguments):
    return client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": id_, "method": "tools/call",
              "params": {"name": name, "arguments": arguments}},
    ).json()["result"]


def test_mcp_server_tools_list_and_calls(client):
    init = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init.status_code == 200
    assert init.json()["result"]["serverInfo"]["name"] == "open-voices-library-mcp"

    tools_resp = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    tools = {t["name"]: t for t in tools_resp.json()["result"]["tools"]}
    assert {"search_voices", "list_regions", "get_voice_sample", "purchase_voice_licence", "verify_licence"} <= set(tools)
    props = tools["search_voices"]["inputSchema"]["properties"]
    assert list(props) == ["ethnic_group", "gender", "age_group", "country"]

    sdata = _mcp(client, 3, "search_voices", {"ethnic_group": "Shona-Zezuru"})["structuredContent"]
    assert sdata["count"] == 2
    assert all(v["ethnic_group"] == "Shona-Zezuru" for v in sdata["voices"])
    for removed in ({"language": "Shona"}, {"query": "Shona"}, {"region": "Southern Africa"}):
        assert _mcp(client, 11, "search_voices", removed)["isError"] is True

    filtered = _mcp(
        client, 7, "search_voices",
        {"country": "BW", "ethnic_group": "Kalanga", "gender": "male", "age_group": "young-adult"},
    )["structuredContent"]
    assert filtered["count"] == 1

    regions = _mcp(client, 8, "list_regions", {})["structuredContent"]
    assert regions["count"] == 5

    voice_id = sdata["voices"][0]["id"]
    detail = _mcp(client, 10, "get_voice_sample", {"voice_id": voice_id})["structuredContent"]
    assert len(detail["voice"]["clips"]) == 3
    assert detail["voice"]["licence_type"] == "buyout"

    unpaid = _mcp(client, 4, "purchase_voice_licence", {"voice_id": voice_id})["structuredContent"]
    assert unpaid["status"] == "payment_required"

    paid = _mcp(
        client, 5, "purchase_voice_licence",
        {"voice_id": voice_id, "payment_header": _make_x402_header("500000"), "holder_id": "agent-demo-01"},
    )["structuredContent"]
    assert paid["status"] == "licensed"
    licence_id = paid["licence"]["id"]

    ver = _mcp(client, 6, "verify_licence", {"licence_id": licence_id})["structuredContent"]
    assert ver["valid"] is True


def test_migration_removes_first_language_and_keeps_data(client, tmp_path):
    from app import database

    path = tmp_path / "test_library.db"
    db = sqlite3.connect(path)
    db.execute("ALTER TABLE voices ADD COLUMN first_language TEXT NOT NULL DEFAULT ''")
    db.execute("ALTER TABLE voices ADD COLUMN first_language_iso639_3 TEXT NOT NULL DEFAULT ''")
    db.execute("PRAGMA user_version = 2")
    db.commit()
    db.close()

    database.init_db(path, tmp_path / "audio")

    db = sqlite3.connect(path)
    cols = {r[1] for r in db.execute("PRAGMA table_info(voices)")}
    assert not {"first_language", "first_language_iso639_3"} & cols
    assert db.execute("SELECT COUNT(*) FROM voices").fetchone()[0] == 24
    assert db.execute("SELECT COUNT(*) FROM clips").fetchone()[0] == 72
    assert db.execute("PRAGMA user_version").fetchone()[0] == database.SCHEMA_VERSION
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    db.close()
