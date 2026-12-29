# Open Voices Library App

The standalone, server-hosted catalogue for **Open Voices**: specific ethnic audio voice samples that license authentic accents from countries and regions. Every sample is **English spoken with the accent of an ethnic group**. Licences are buyouts.

Each catalogue entry is a **sample set** (called a "voice" in the API): one ethnic group, gender, age group and country, with three English clips of 30 s, 1 min and 3 min. Only approved sets are listed.

* **Account**: Email+password registration and sign-in (scrypt hashing), session cookies (Secure over HTTPS), local-only `?next=` redirects.
* **Dashboard**: Script Render Studio, Recent Renders, Account Library with minute balances and licences.
* **Purchase**: Dedicated prototype checkout page.
* **Catalogue**: Trending dashboard, four filters (ethnic group, gender, age, country), coverage map.
* **Docs**: Two-column layout with left sidebar (`.docs-sidebar`) for API, Agent Integration, MCP, Recording Script.

> **Roadmap:** multi-speaker **dialogues** are planned and not built. See [`DESIGN.md`](./DESIGN.md) and [`EXECUTION_PLAN.md`](./EXECUTION_PLAN.md).

---

## Example Data

The prototype seeds 24 example sets (`is_example_data: true`) for the pilot countries **Zambia, Zimbabwe, Botswana and Namibia**, plus **Kenya** as the control. Ethnic groups come from the project ethnic-groups table. Only adult age groups are included, matching the pilot (no minors). 22 sets are approved and listed; one pending and one rejected set are seeded to show that unapproved sets stay hidden. Clip audio is placeholder tones, and every speaker reads the same English elicitation script, "A Map of Voices", which is stored and shown once (`GET /api/v1/recording-script`).

If a database from the earlier generic prototype exists, its old catalogue tables are dropped and recreated on start-up; user accounts are kept. If a database still has the retired first-language, description or per-voice script columns, start-up removes them and keeps everything else.

## Catalogue presentation

* Each card shows its tag (for example `en-ZM-x-bemba-f-adult-lusaka`), with the full sample ID on hover. Where Wikipedia lists a flag for the ethnic group, it appears left of the title: Bemba ([source](https://en.wikipedia.org/wiki/Bemba_people)) and Lozi ([source](https://en.wikipedia.org/wiki/Lozi_people)).

* Age groups have provisional ranges, pending owner confirmation: child 5–12, teen 13–17, young adult 18–24, adult 25–39, middle age 40–59, old 60+. The API and MCP return `age_range`.
* Every speaker reads the same script, "A Map of Voices". It is stored once in `recording_scripts`, served at `GET /api/v1/recording-script` and shown once on the page.
* Voice cards show no description, script or licence text. Licence records are still issued and available through the API and MCP.
* The interface uses the Open Voices logo colours (ink `#1e1b17`, cream `#f3e9d8`, accent `#e08a5a`) and a local copy of the logo, `app/static/open-voices-logo.svg`.


---

## Quick Start

Requires Python 3.11+.

```bash
cd library-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: copy and adjust environment settings (defaults work out of the box)
cp .env.example .env

uvicorn app.main:app --reload --port 8000
```

* **Web UI**: http://localhost:8000
* **Docs**: http://localhost:8000/docs/library
* **Health check**: http://localhost:8000/health

## Legacy accounts

Registering with an email left over from the earlier passwordless sign-in replaces that empty account. Accounts with a password or any data are never replaced.

## Deployment

The library is hosted at [library.openvoices.blackboxmerkle.xyz](https://library.openvoices.blackboxmerkle.xyz) on the shared VPS.

* It runs in a Docker container named `openvoices-library` on port 8000, built from `/opt/openvoices-library/src`.
* The database and audio are stored in `/opt/openvoices-library/data`.
* The server's shared Caddy proxy forwards the domain to the container over the `botiny_default` network.
* To redeploy, copy the updated `library-app` into `/opt/openvoices-library/src`, rebuild the `openvoices-library:local` image and restart the container.

---

## Running Tests

```bash
pytest -v
```

Tests use temporary SQLite databases and audio folders.

---

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_PATH` | `data/library.db` | SQLite database file path |
| `AUDIO_STORAGE_DIR` | `data/audio` | Folder for placeholder clip WAVs and rendered audio |
| `RENDERER_BACKEND` | `stub` | Renderer backend (`stub` = `StubWavRenderer`) |
| `X402_NETWORK` | `eip155:84532` | CAIP-2 network ID (Base Sepolia testnet) |
| `X402_NETWORK_NAME` | `base-sepolia` | Network label |
| `X402_USDC_ASSET` | `0x036CbD53842c5426634e7929541eC2318f3dCF7e` | Base Sepolia testnet USDC contract |
| `X402_PAY_TO` | `0x000000000000000000000000000000000000dEaD` | Receiving wallet (replace with your testnet wallet) |
| `X402_SAMPLE_PRICE_USDC` | `0.50` | Placeholder sample set + licence price in USDC |
| `X402_MINUTE_PRICE_USDC` | `0.25` | Placeholder rendering minute price in USDC |
| `X402_VERIFY_MODE` | `prototype` | `prototype` (local payload checks) or `facilitator` |
| `X402_FACILITATOR_URL` | *(empty)* | Facilitator base URL when `X402_VERIFY_MODE=facilitator` |
| `ALLOW_STUB_CHECKOUT` | `true` | Enables the prototype stub checkout for web minute purchases |

> **Testnet only**: payments use Base Sepolia testnet USDC and never move real funds.

---

## Agent Access (REST, x402 and MCP)

### 1. Filter by ethnic group, gender, age and country
```bash
curl "http://localhost:8000/api/v1/voices?ethnic_group=Bemba"
curl "http://localhost:8000/api/v1/voices?gender=female&age_group=young-adult&country=ZW"
curl "http://localhost:8000/api/v1/voices?ethnic_group=Kikuyu"
```

Any other query parameter on this endpoint returns HTTP 422.

### 2. Coverage by country
```bash
curl "http://localhost:8000/api/v1/regions"
```

### 3. x402 challenge for a sample set and buyout licence

The web UI has no x402 demo control. Agents still buy samples and buyout licences through the REST API or the MCP server using x402.
```bash
curl -i -X POST "http://localhost:8000/api/v1/voices/en-ZM-x-bemba-f-adult-lusaka-20261229-001/sample/purchase"
```
The response is HTTP `402` with a `PAYMENT-REQUIRED` header and x402 JSON body for Base Sepolia USDC. Resending with a valid `X-PAYMENT` (or `PAYMENT-SIGNATURE`) header records the payment, issues a buyout licence and returns the licensed sample URL.

### 4. MCP server (HTTP JSON-RPC)
```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"search_voices","arguments":{"ethnic_group":"Shona-Zezuru","gender":"female","age_group":"young-adult","country":"ZW"}}}'
```

MCP tools: `search_voices` (ethnic group, gender, age, country), `list_regions`, `get_voice_sample`, `purchase_voice_licence`, `verify_licence`.

Stdio transport for local MCP clients:
```bash
python -m app.mcp_server
```

---

## What Works vs What Is Stubbed

### Working in this prototype
* Standalone FastAPI server, SQLite database, Jinja2/Leaflet web UI
* Ethnic-group English accent catalogue with filters for ethnic group, gender, age and country
* Approved-only listing and selling
* Coverage map by country and region
* Email login/logout with session cookies and Bearer tokens
* Rendering minute balances per voice with duration-based deduction
* Script rendering workflow with downloadable WAV output and SHA-256 buyout licence records
* REST API with OpenAPI docs, x402 `402 Payment Required` flow for Base Sepolia USDC, and MCP server (HTTP and stdio)

### Stubbed / prototype-only
* **Seed data**: 24 example sets; clip audio is placeholder tones (target lengths 30 s, 1 min, 3 min are stored as metadata).
* **Login**: email only, no password, magic link or OAuth.
* **Renderer**: `StubWavRenderer` produces placeholder tones standing in for English speech in the selected accent.
* **Consent, ID verification and approval**: stored as status fields on the seed data; capture and review happen outside this app.
* **x402 verification**: `prototype` mode by default, no on-chain settlement.
* **Web checkout**: stub checkout for buying rendering minutes in the UI.
* **Prices and licence wording**: placeholders.
