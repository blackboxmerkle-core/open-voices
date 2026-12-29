# Open Voices Library App (Standalone Prototype)

A standalone, single-server prototype of the **Open Voices Library App**.

* **Search voices by language** (name, ISO code, region, or free text)
* **Interactive region map** (Leaflet + OpenStreetMap) showing covered regions and voice counts
* **Simple email login** (prototype session cookie + Bearer token)
* **Buy rendering minutes per voice** (prototype stubbed web checkout or x402 USDC on Base Sepolia testnet)
* **Paste a script & render audio** via a pluggable `VoiceRenderer` interface, deducting rendered duration from your voice balance and issuing a licence with a SHA-256 hash
* **Agent access**: REST API with OpenAPI docs (`/docs`), **MCP server** (`POST /mcp` and stdio), and **x402 USDC on Base Sepolia testnet** for purchasing voice samples and licences

> **Roadmap Note**: Multi-speaker **Dialogues** are a planned roadmap feature and are intentionally not built in this prototype. See [`DESIGN.md`](./DESIGN.md) and [`EXECUTION_PLAN.md`](./EXECUTION_PLAN.md).

---

## Quick Start

Requires Python 3.11+.

```bash
cd library-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: copy and adjust environment settings (sensible defaults work out of the box)
cp .env.example .env

# Run the server
uvicorn app.main:app --reload --port 8000
```

Open:
* **Web UI**: http://localhost:8000
* **OpenAPI / Swagger UI**: http://localhost:8000/docs
* **Health check**: http://localhost:8000/health

---

## Running Tests

```bash
pytest -v
```

All tests use isolated temporary SQLite databases and audio directories.

---

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_PATH` | `data/library.db` | SQLite database file path |
| `AUDIO_STORAGE_DIR` | `data/audio` | Directory for seeded preview WAVs and rendered audio |
| `RENDERER_BACKEND` | `stub` | Renderer backend (`stub` = `StubWavRenderer`) |
| `X402_NETWORK` | `eip155:84532` | CAIP-2 network ID (Base Sepolia testnet) |
| `X402_NETWORK_NAME` | `base-sepolia` | Human-readable network label |
| `X402_USDC_ASSET` | `0x036CbD53842c5426634e7929541eC2318f3dCF7e` | Base Sepolia testnet USDC contract |
| `X402_PAY_TO` | `0x000000000000000000000000000000000000dEaD` | Receiving wallet address (replace with your testnet wallet) |
| `X402_SAMPLE_PRICE_USDC` | `0.50` | Default sample + licence price in USDC |
| `X402_MINUTE_PRICE_USDC` | `0.25` | Default rendering minute price in USDC |
| `X402_VERIFY_MODE` | `prototype` | `prototype` (local x402 payload validation) or `facilitator` |
| `X402_FACILITATOR_URL` | *(empty)* | Facilitator base URL when `X402_VERIFY_MODE=facilitator` |
| `ALLOW_STUB_CHECKOUT` | `true` | Enables prototype stubbed checkout for human web minute purchases |

> **Testnet Only**: This prototype targets Base Sepolia testnet USDC and never moves real funds or uses server-held payer private keys.

---

## Agent Access (REST, x402 & MCP)

### 1. Search voices by language
```bash
curl "http://localhost:8000/api/v1/voices?language=Yoruba"
```

### 2. Trigger an x402 `402 Payment Required` challenge for a voice sample
```bash
curl -i -X POST "http://localhost:8000/api/v1/voices/ov-yor-001/sample/purchase"
```
The response returns HTTP `402`, a `PAYMENT-REQUIRED` header (base64 JSON), and an x402 JSON body specifying Base Sepolia USDC payment requirements. Resending the request with a valid `X-PAYMENT` (or `PAYMENT-SIGNATURE`) header records the payment, issues a licence, and returns the licensed sample URL.

### 3. Call the MCP server (HTTP JSON-RPC)
```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

Exposed MCP tools:
* `search_voices`
* `list_regions`
* `get_voice_sample`
* `purchase_voice_licence`
* `verify_licence`

You can also run the MCP server over **stdio** for local MCP clients:
```bash
python -m app.mcp_server
```

---

## What Works vs What Is Stubbed

### Working in this prototype
* Standalone FastAPI server + SQLite database + Jinja2/Leaflet web UI
* Search voices by language, ISO code, region, and free text
* Interactive Leaflet/OpenStreetMap map of covered regions
* Email login/logout with session cookies and Bearer tokens
* Per-voice rendering minute balances and automatic duration-based deduction
* Script rendering workflow with playable/downloadable WAV output and SHA-256 licence records
* REST API with OpenAPI docs (`/docs`)
* x402 `402 Payment Required` protocol headers/payloads for Base Sepolia USDC + licence issuance
* Built-in MCP server (both HTTP `POST /mcp` and stdio)

### Stubbed / Prototype-Only
* **Seed Data**: 8 example voices clearly marked as example data (`is_example_data: true`).
* **Authentication**: Email-only prototype login (no password, magic link, or OAuth yet).
* **Voice Renderer**: `StubWavRenderer` synthesizes deterministic placeholder speech-cadence WAV audio on CPU behind the pluggable `VoiceRenderer` interface.
* **x402 Verification**: Defaults to `X402_VERIFY_MODE=prototype` (validates x402 payload fields locally without on-chain settlement) unless configured with an external `X402_FACILITATOR_URL`.
* **Human Web Checkout**: Supports a clearly labelled prototype stub checkout for buying rendering minutes in the UI alongside the x402 endpoint.
