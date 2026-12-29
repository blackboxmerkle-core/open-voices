# Open Voices Library App — Standalone Design Document

---

## 1. Overview & Standalone Boundary

The **Open Voices Library App** is a standalone web application and agent portal designed to catalogue, explore, license, and render consented voice profiles representing diverse regional languages, accents, and tones. 

### What the App Does
* **Voice Catalogue & Regional Map:** Displays a searchable, filterable catalogue of consented voices, backed by a geographic coverage map plotting voices by regional coordinates.
* **Voice Rendering Minutes:** Manages per-voice rendering minute balances, tracking available capacity for script synthesis.
* **Single-Voice Script Rendering:** Allows users and AI agents to submit custom text scripts and render them into synthetic audio using a pluggable text-to-speech (TTS) rendering architecture.
* **Direct Agent Access & Payments:** Provides programmatic access via a built-in Model Context Protocol (MCP) server, a standard REST API, and integrated **x402 USDC on Base** micropayments for voice samples and commercial script licences.

### Standalone Boundary
This application is **100% standalone**. It does not depend on, communicate with, or import components from external applications or companion applications. All voice records, audio assets, user accounts, minute balances, and licensing records are self-contained within the application's local database and storage directory.

---

## 2. Architecture (Prototype)

The prototype is engineered as a monolithic Python application designed for straightforward deployment, local testing, and inspection.

### Technology Stack
* **Web Framework & API:** FastAPI (handling both HTML UI routes and REST endpoints).
* **Database:** SQLite accessed directly through Python's `sqlite3` module (`app/database.py`).
* **Frontend UI:** Server-side rendered Jinja2 templates using inline CSS and Leaflet.js (OpenStreetMap tiles) for the interactive regional coverage map.
* **Audio Storage:** Local filesystem (`./data/audio/`) storing generated sample clips and rendered script outputs.
* **Rendering Engine:** Pluggable `VoiceRenderer` abstract base class.
* **Agent Integration:** Built-in Model Context Protocol (MCP) server supporting both HTTP POST (`/mcp`) and `stdio` transports.

### ASCII Architecture Diagram

```
 +-------------------------------------------------------------------+
 |                      Open Voices Library App                      |
 |                                                                   |
 |  +------------------+    +------------------+    +-------------+  |
 |  |  Jinja2 + HTML   |    |    REST API      |    |  MCP Server |  |
 |  |  Leaflet.js Map  |    |  (FastAPI /docs) |    | (HTTP/stdio)|  |
 |  +--------+---------+    +--------+---------+    +------+------+  |
 |           |                       |                     |         |
 |           +-----------------------+---------------------+         |
 |                                   |                               |
 |                    +--------------v--------------+                |
 |                    |    FastAPI Core Services    |                |
 |                    +--------------+--------------+                |
 |                                   |                               |
 |         +-------------------------+-------------------------+     |
 |         |                         |                         |     |
 |  +------v------+           +------v------+           +------v---+ |
 |  | SQLite DB   |           | Local Audio |           | Pluggable| |
 |  | (Data Store)|           | Storage     |           | Renderer | |
 |  +-------------+           +-------------+           +----------+ |
 |                                                                   |
 +-------------------------------------------------------------------+
```

---

## 3. Core Capabilities & Data Model

### Users & Sessions
* `users`: `id`, `email`, `display_name`, `created_at`.
* `sessions`: `token`, `user_id`, `created_at`.
* Prototype login accepts an email address with no password or verification, and issues a session cookie or Bearer token.

### Voices & Example Seed Data
The application seeds **8 example voices**, each marked `is_example_data`. These are placeholders, not real speakers.

| ID | Voice | Language | Region | Location |
| :--- | :--- | :--- | :--- | :--- |
| `ov-yor-001` | Amina | Yoruba | West Africa | Lagos, Nigeria |
| `ov-swa-002` | Juma | Swahili | East Africa | Nairobi, Kenya |
| `ov-zul-003` | Nandi | Zulu | Southern Africa | Durban, South Africa |
| `ov-amh-004` | Dawit | Amharic | Horn of Africa | Addis Ababa, Ethiopia |
| `ov-sna-005` | Tendai | Shona | Southern Africa | Harare, Zimbabwe |
| `ov-hau-006` | Zainab | Hausa | West Africa | Kano, Nigeria |
| `ov-wol-007` | Moussa | Wolof | West Africa | Dakar, Senegal |
| `ov-twi-008` | Efua | Twi (Akan) | West Africa | Accra, Ghana |

Each voice stores language, language code, dialect, region, country, city, coordinates, gender, style, description, sample details, licence terms and prices.

### Search and Map
* Voices can be searched by language name or code, region and free text.
* The Leaflet map shows the regions covered, using the coordinates stored on each voice.

### Per-Voice Rendering Minute Balances
* `minute_balances` holds `minutes_remaining` for each user and voice pair.
* Users buy minutes for a chosen voice through `POST /api/v1/voices/{voice_id}/minutes/purchase`, using either the x402 flow or the prototype stub checkout.

### Single-Voice Script Rendering
* A logged-in user pastes a script and renders it with a chosen voice through `POST /api/v1/renders`.
* `VoiceRenderer.render(script_text, voice_id, language_code, base_pitch_hz)` returns a `RenderResult` with the audio bytes, duration and SHA-256 hash.
* `StubWavRenderer` estimates duration at about 150 words per minute (between 2 and 120 seconds) and produces a placeholder tone of up to 12 seconds. It does not produce speech.
* The estimated duration is deducted from the user's balance for that voice, and the render is stored in `renders`.

### Licensing
A licence record is issued for sample purchases and for renders. `licences` stores `id`, `licence_type`, `voice_id`, `holder_id`, `content_sha256`, `terms`, `payment_ref`, `metadata_json` and `issued_at`.

---

## 4. Agent Access: REST API, MCP Server & x402 Payments

### REST API & OpenAPI
OpenAPI documentation is at `/docs`.

| Area | Endpoints |
| :--- | :--- |
| System | `GET /health` |
| Auth | `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` |
| Catalogue | `GET /api/v1/voices`, `GET /api/v1/voices/{voice_id}`, `GET /api/v1/voices/{voice_id}/preview`, `GET /api/v1/regions` |
| Minutes | `GET /api/v1/minutes`, `POST /api/v1/voices/{voice_id}/minutes/purchase` |
| Renders | `POST /api/v1/renders`, `GET /api/v1/renders`, `GET /api/v1/renders/{render_id}/audio` |
| Samples | `POST /api/v1/voices/{voice_id}/sample/purchase`, `GET /api/v1/voices/{voice_id}/sample` |
| Licences | `GET /api/v1/licences`, `GET /api/v1/licences/{licence_id}` |
| x402 | `GET /api/v1/x402/config` |

### Model Context Protocol (MCP) Server
Available over HTTP (`POST /mcp`) and `stdio` (`python -m app.mcp_server`).
1. `search_voices`: search by language, region or free text.
2. `list_regions`: list covered regions with coordinates, languages and voice counts.
3. `get_voice_sample`: inspect a sample's metadata, hash, licence terms and payment requirements.
4. `purchase_voice_licence`: buy a sample and receive a licence using an x402 payment header.
5. `verify_licence`: look up an issued licence by ID.

### x402 USDC on Base Sepolia Integration
Configured for the Base Sepolia testnet. See [`README.md`](./README.md) for the full environment variable list.
* `X402_NETWORK`: `eip155:84532`
* `X402_USDC_ASSET`: `0x036CbD53842c5426634e7929541eC2318f3dCF7e`
* `X402_PAY_TO`: receiving address (placeholder by default)
* `X402_SAMPLE_PRICE_USDC`: `0.50` and `X402_MINUTE_PRICE_USDC`: `0.25` (placeholder prices)
* `X402_VERIFY_MODE`: `prototype` (default) or `facilitator`
* `X402_FACILITATOR_URL`: facilitator base URL

Requests without payment get `402 Payment Required`. In `prototype` mode the server only checks the payload fields and records a simulated payment in `x402_payments`. `facilitator` mode calls a facilitator's `/verify` endpoint but does not settle payments. No real funds move.

---

## 5. Prototype Decisions & What Is Stubbed

| Component / Feature | Implementation Status | Prototype Decision / Description |
| :--- | :--- | :--- |
| **User Authentication** | Stubbed | Simple email login without password verification or magic links; identifies user by submitted string. |
| **x402 Payment Settlement** | Structural Prototype | Implements x402 payment header verification and 402 challenge responses. Does not execute live on-chain escrow or verify mainnet transactions; relies on testnet signatures or mock transaction hashes in prototype mode. |
| **Human Web Checkout** | Stubbed | Prototype stub checkout credits minutes without processing a payment (`ALLOW_STUB_CHECKOUT`). |
| **TTS Rendering Engine** | Stubbed (`StubWavRenderer`) | Generates synthesized sine-wave WAV files locally on CPU to guarantee zero external API dependencies during prototype testing. |
| **Voice Catalogue** | Implemented (Seeded) | 8 pre-configured African language voices with complete metadata and geographic coordinates. |
| **Regional Map** | Implemented | Leaflet.js interactive map rendering voice locations dynamically from SQLite records. |

---

## 6. Roadmap

### Dialogues (Multi-Speaker Rendering) — *Future Roadmap Feature*
*Multi-speaker dialogue rendering is explicitly documented as a future roadmap feature.* It is **not** part of the current prototype. Future capabilities will include:
* Multi-character script authoring and parsing (assigning lines to distinct voice profiles).
* Turn-taking timing, pacing control, and natural conversational overlap handling.
* Granular per-voice minute accounting across multiple speakers within a single rendering job.

### Subsequent Roadmap Milestones
1. **Production TTS Engine Integration:** Replace `StubWavRenderer` with production-grade open-weights multilingual TTS models (e.g., Bark, XTTS, or VITS).
2. **Production x402 Facilitator & Mainnet Settlement:** Transition from Base Sepolia testnet verification to robust mainnet USDC settlement with automated facilitator hooks.
3. **Production Authentication & Royalties:** Implement secure magic links / OAuth / API key management alongside automated speaker royalty payout tracking.
4. **Self-Serve Onboarding & Consent Workflows:** Build end-to-end web workflows for independent voice contributors to record consent, upload audio samples, and manage their profiles.

---

## 7. Open Questions for the Owner

1. **Production Authentication:** What authentication standard is preferred for production deployment (e.g., Magic Link email auth, OAuth2/OIDC via Google/GitHub, or API keys for developer/agent access)?
2. **Production TTS Engine:** Which specific production text-to-speech model or neural synthesis pipeline should replace the prototype `StubWavRenderer`?
3. **Pricing Structure:** What are the definitive commercial rates for `X402_SAMPLE_PRICE_USDC` and `X402_MINUTE_PRICE_USDC` in production?
4. **Licence Template Text:** What specific legal terms and disclaimers must be embedded in the generated cryptographic licence records?
5. **Human User Checkout:** Should human web users be required to pay via crypto/x402 exclusively, or should traditional fiat payment gateways (e.g., Stripe) be integrated alongside USDC?
