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
* **Database:** SQLite with an async-compatible or lightweight synchronous query layer.
* **Frontend UI:** Server-side rendered Jinja2 templates incorporating Tailwind CSS (via CDN) and Leaflet.js for the interactive regional coverage map.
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
* **User Entity:** Stores basic profile data: `id`, `email`, `created_at`.
* **Session Prototype:** Uses simple cookie-based or header-based user identification linked to the email address (no complex password hashing or federated OAuth is required for the prototype).

### Voices & Example Seed Data
The application initializes with **8 clearly labelled example African language voices**, complete with geographic coordinates for the regional coverage map:

1. **Amina Diallo** (Wolof — Dakar, Senegal) | `14.6928° N, 17.4467° W`
2. **Kwame Mensah** (Twi — Accra, Ghana) | `5.6037° N, 0.1870° W`
3. **Zola Dlamini** (isiZulu — Johannesburg, South Africa) | `26.2041° S, 28.0473° E`
4. **Fatima Bello** (Hausa — Kano, Nigeria) | `12.0022° N, 8.5920° E`
5. **Kiprono Koech** (Swahili / Kalenjin accent — Eldoret, Kenya) | `0.5143° N, 35.2698° E`
6. **Chinyere Okoye** (Igbo — Enugu, Nigeria) | `6.4531° N, 7.4951° E`
7. **Abdi Farah** (Somali — Hargeisa, Somaliland) | `9.5600° N, 44.0650° E`
8. **Nyandeng Deng** (Dinka — Juba, South Sudan) | `4.8594° N, 31.5713° E`

### Per-Voice Rendering Minute Balances
* Tracks available rendering capacity per voice profile.
* Each voice entity includes a `minutes_remaining` integer or float field.
* Administrative or test endpoints allow topping up minute balances.

### Single-Voice Script Rendering
* **`VoiceRenderer` ABC:** Defines the standard interface for text-to-speech synthesis:
  ```python
  class VoiceRenderer(ABC):
      @abstractmethod
      def render(self, voice_id: str, script: str) -> tuple[str, float]:
          """Renders script text to audio file. Returns (audio_file_path, duration_seconds)."""
          pass
  ```
* **`StubWavRenderer`:** The default prototype implementation. It generates a short, deterministic, playable WAV tone on the CPU, calculates duration based on text length or fixed parameters, saves the file locally, and deducts the corresponding duration (in minutes) from the voice's minute balance.

### Licensing
Issues cryptographically traceable digital licences for both sample purchases and rendered script outputs. 
* **Licence Data Fields:**
  * `licence_id`: UUIDv4
  * `holder`: User email or Agent identifier
  * `voice_id`: Target voice identifier
  * `content_hash`: SHA-256 hash of the generated audio asset or script
  * `terms`: Commercial / Non-Commercial usage rights summary
  * `payment_reference`: x402 payment transaction hash or receipt reference
  * `issued_at`: Timestamp

---

## 4. Agent Access: REST API, MCP Server & x402 Payments

### REST API & OpenAPI
* Full OpenAPI documentation available automatically at `/docs`.
* Standard endpoints for listing voices, querying metadata, fetching audio samples, initiating script rendering, and verifying licences.

### Model Context Protocol (MCP) Server
The application exposes a built-in MCP server supporting both HTTP POST (`/mcp`) and `stdio` execution. It registers the following tools for AI agents:
1. `search_voices`: Query voices by language, region, accent, or gender.
2. `list_regions`: Retrieve geographic boundaries and voice density per region.
3. `get_voice_sample`: Retrieve metadata and audio sample access for a specific voice.
4. `purchase_voice_licence`: Initiate an x402-gated purchase for voice usage rights.
5. `verify_licence`: Validate an existing licence ID and content SHA-256 hash.

### x402 USDC on Base Sepolia Integration
Micro-transactions are implemented via the **x402 protocol specification** operating on the **Base Sepolia testnet** (`eip155:84532`). 

* **Configuration (Environment Variables):**
  * `X402_NETWORK`: `eip155:84532`
  * `X402_USDC_ASSET`: `0x036CbD53842c5426634e7929541e273184e81322` (Base Sepolia USDC)
  * `X402_PAY_TO`: Beneficiary wallet address
  * `X402_SAMPLE_PRICE_USDC`: Cost per sample download (e.g., `0.10`)
  * `X402_MINUTE_PRICE_USDC`: Cost per rendered minute (e.g., `0.50`)
  * `X402_VERIFY_MODE`: `strict` or `permissive` (prototype mode)
  * `X402_FACILITATOR_URL`: Optional external facilitator endpoint

* **Constraint Compliance:** The application uses **no real funds** and holds **no server-side payer private key**. When an agent or client requests a paid resource without a valid payment header, the server returns an HTTP `402 Payment Required` response containing the required payment parameters (recipient, asset, amount, network).

---

## 5. Prototype Decisions & What Is Stubbed

| Component / Feature | Implementation Status | Prototype Decision / Description |
| :--- | :--- | :--- |
| **User Authentication** | Stubbed | Simple email login without password verification or magic links; identifies user by submitted string. |
| **x402 Payment Settlement** | Structural Prototype | Implements x402 payment header verification and 402 challenge responses. Does not execute live on-chain escrow or verify mainnet transactions; relies on testnet signatures or mock transaction hashes in prototype mode. |
| **Human Web Checkout** | Stubbed | Optional UI card/fiat payment button simulated via a mock modal acknowledging test payment. |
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
