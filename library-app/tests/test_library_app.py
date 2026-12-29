"""End-to-end tests for the standalone Open Voices Library App prototype."""

from __future__ import annotations

import base64
import json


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


def test_health_and_homepage(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["standalone"] is True

    home = client.get("/")
    assert home.status_code == 200
    assert "Open Voices" in home.text


def test_search_voices_by_language_and_regions(client):
    all_voices = client.get("/api/v1/voices").json()
    assert len(all_voices) >= 8
    assert all(v["is_example_data"] is True for v in all_voices)

    # Search by language name
    yoruba = client.get("/api/v1/voices", params={"language": "Yoruba"}).json()
    assert len(yoruba) == 1
    assert yoruba[0]["language_code"] == "yo"

    # Search by ISO language code
    swahili = client.get("/api/v1/voices", params={"language": "sw"}).json()
    assert len(swahili) == 1
    assert swahili[0]["language"] == "Swahili"

    # Search by region
    west = client.get("/api/v1/voices", params={"region": "West Africa"}).json()
    assert len(west) >= 3

    # Regions map endpoint
    regions = client.get("/api/v1/regions").json()
    assert len(regions) >= 5
    for reg in regions:
        assert "latitude" in reg and "longitude" in reg
        assert reg["voice_count"] >= 1
        assert len(reg["languages"]) >= 1

    # Preview WAV audio is playable
    prev = client.get(f"/api/v1/voices/{yoruba[0]['id']}/preview")
    assert prev.status_code == 200
    assert prev.headers["content-type"].startswith("audio/wav")
    assert prev.content[:4] == b"RIFF"


def test_login_session_and_logout(client):
    # Unauthenticated check
    assert client.get("/api/v1/auth/me").status_code == 401

    # Email login sets cookie and returns bearer token
    login = client.post("/api/v1/auth/login", json={"email": "taurai@example.org"})
    assert login.status_code == 200
    body = login.json()
    assert body["user"]["email"] == "taurai@example.org"
    token = body["session_token"]
    assert token.startswith("ovs_")

    # Cookie works
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "taurai@example.org"

    # Bearer header works
    me_bearer = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_bearer.status_code == 200

    # Logout invalidates session
    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_buy_minutes_and_render_script_with_licence(client):
    # Login first
    login = client.post("/api/v1/auth/login", json={"email": "producer@example.org"})
    assert login.status_code == 200

    voice_id = "ov-yor-001"

    # Rendering without minutes fails with 402
    no_bal = client.post(
        "/api/v1/renders",
        json={"voice_id": voice_id, "script_text": "Hello Open Voices."},
    )
    assert no_bal.status_code == 402

    # Purchase 5 minutes via prototype stub checkout
    buy = client.post(
        f"/api/v1/voices/{voice_id}/minutes/purchase",
        json={"minutes": 5.0, "checkout_mode": "stub"},
    )
    assert buy.status_code == 200
    assert buy.json()["minutes_remaining"] == 5.0

    # Balances list reflects 5.0 minutes
    bals = client.get("/api/v1/minutes").json()
    assert len(bals) == 1
    assert bals[0]["voice_id"] == voice_id
    assert bals[0]["minutes_remaining"] == 5.0

    # Render a pasted script
    script = "Welcome to Open Voices. This is a standalone prototype voice rendering test script."
    rnd = client.post(
        "/api/v1/renders",
        json={"voice_id": voice_id, "script_text": script},
    )
    assert rnd.status_code == 200
    rdata = rnd.json()
    assert rdata["voice_id"] == voice_id
    assert rdata["duration_seconds"] >= 2.0
    assert rdata["minutes_deducted"] > 0
    assert rdata["minutes_remaining"] < 5.0
    assert rdata["licence"]["licence_type"] == "render"
    assert rdata["licence"]["content_sha256"] == rdata["sha256_hash"]

    # Download rendered WAV
    audio = client.get(rdata["audio_url"])
    assert audio.status_code == 200
    assert audio.content[:4] == b"RIFF"

    # Licence lookup works
    lic = client.get(f"/api/v1/licences/{rdata['licence']['id']}")
    assert lic.status_code == 200
    assert lic.json()["voice_id"] == voice_id


def test_x402_payment_required_and_sample_purchase(client):
    voice_id = "ov-swa-002"

    # 1. Without X-PAYMENT header -> 402 Payment Required with x402 headers & payload
    r402 = client.post(f"/api/v1/voices/{voice_id}/sample/purchase")
    assert r402.status_code == 402
    assert "PAYMENT-REQUIRED" in r402.headers
    body = r402.json()
    assert body["x402Version"] == 2
    assert len(body["accepts"]) == 1
    accept = body["accepts"][0]
    assert accept["scheme"] == "exact"
    assert accept["network"] == "eip155:84532"
    assert accept["asset"] == "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
    assert int(accept["maxAmountRequired"]) == 500000  # 0.50 USDC

    # 2. Direct sample download without licence also returns 402
    dl402 = client.get(f"/api/v1/voices/{voice_id}/sample")
    assert dl402.status_code == 402

    # 3. With valid prototype x402 payment header -> 200 + Licence + PAYMENT-RESPONSE header
    header = _make_x402_header("500000")
    paid = client.post(
        f"/api/v1/voices/{voice_id}/sample/purchase",
        headers={"X-PAYMENT": header},
    )
    assert paid.status_code == 200
    assert "PAYMENT-RESPONSE" in paid.headers
    pdata = paid.json()
    assert pdata["voice_id"] == voice_id
    assert pdata["network"] == "eip155:84532"
    assert pdata["licence"]["licence_type"] == "sample"

    # 4. Licensed sample download succeeds with issued licence_id
    sample_wav = client.get(pdata["sample_url"])
    assert sample_wav.status_code == 200
    assert sample_wav.content[:4] == b"RIFF"

    # 5. Minute purchase also supports x402 flow (402 then 200)
    client.post("/api/v1/auth/login", json={"email": "x402user@example.org"})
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


def test_mcp_server_tools_list_and_calls(client):
    # Initialize
    init = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    )
    assert init.status_code == 200
    assert init.json()["result"]["serverInfo"]["name"] == "open-voices-library-mcp"

    # List tools
    tools_resp = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    )
    assert tools_resp.status_code == 200
    tool_names = {t["name"] for t in tools_resp.json()["result"]["tools"]}
    assert {
        "search_voices",
        "list_regions",
        "get_voice_sample",
        "purchase_voice_licence",
        "verify_licence",
    }.issubset(tool_names)

    # Call search_voices
    search = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "search_voices", "arguments": {"language": "Shona"}},
        },
    )
    assert search.status_code == 200
    sdata = search.json()["result"]["structuredContent"]
    assert sdata["count"] == 1
    assert sdata["voices"][0]["id"] == "ov-sna-005"

    # Call purchase_voice_licence without payment -> returns payment_required
    unpaid = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "purchase_voice_licence", "arguments": {"voice_id": "ov-sna-005"}},
        },
    )
    assert unpaid.status_code == 200
    assert unpaid.json()["result"]["structuredContent"]["status"] == "payment_required"

    # Call purchase_voice_licence with payment_header -> returns licence
    paid = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "purchase_voice_licence",
                "arguments": {
                    "voice_id": "ov-sna-005",
                    "payment_header": _make_x402_header("500000"),
                    "holder_id": "agent-demo-01",
                },
            },
        },
    )
    assert paid.status_code == 200
    pdata = paid.json()["result"]["structuredContent"]
    assert pdata["status"] == "licensed"
    licence_id = pdata["licence"]["id"]

    # Call verify_licence
    ver = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "verify_licence", "arguments": {"licence_id": licence_id}},
        },
    )
    assert ver.status_code == 200
    assert ver.json()["result"]["structuredContent"]["valid"] is True
