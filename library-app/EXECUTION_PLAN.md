# Open Voices Library App — Execution Plan

## 1. Delivery Strategy

The Open Voices Library App is executed using an incremental, prototype-first engineering model:

1. **Standalone Monolithic Engine (Phase 1 — Complete):** Build a self-contained single-server application (FastAPI + SQLite + Jinja2 UI + MCP server) that handles voice catalog browsing, interactive map exploration, programmatic API access, x402 payment protocol integration, and minute balance management with a pluggable audio renderer stub.
2. **Audio & Compute Infrastructure Scaling (Phase 2):** Connect real open-weights Neural TTS inference engines, cloud object storage (S3/R2), and asynchronous worker queues without breaking the core domain model established in Phase 1.
3. **Production Hardening & Settlement (Phase 3):** Transition payment settlement from testnet to live mainnet, upgrade authentication from session stubs to OAuth/magic-links with developer API keys, and implement immutable audit logging.
4. **Catalogue & Dialogue Expansion (Phase 4):** Extend script synthesis to multi-character dialogue scripts and scale consented voice actor onboarding.

---

## 2. Phase 1 — Standalone Working Prototype (Completed)

Phase 1 delivers a fully functional, self-contained web application, REST API, and Model Context Protocol (MCP) server.

### Architecture & Capabilities Implemented
* **Core Framework & Database:** FastAPI web engine backed by SQLite (`library.db`) managed via SQLAlchemy 2.0 async session handlers and Alembic migrations.
* **Web UI & Interactive Discovery:** Jinja2 server-rendered interface integrated with Leaflet.js maps. Users can visually search voices by geographic region, dialect, accent, gender, and language.
* **Authentication & Credit Balances:** Prototype session authentication with local email login, tracking per-user minute balances and purchased voice access rights.
* **Payment Integration:**
  * Web-based minute top-up stub for rapid UI workflow testing.
  * Native x402 protocol integration supporting micropayments via Base Sepolia USDC for paywalled sample downloads (`/voices/{id}/sample.wav`) and direct script rendering (`/api/v1/render`).
* **Synthesis Engine Abstraction:** `VoiceRenderer` interface coupled with `StubWavRenderer`, delivering real synthesized WAV outputs based on text input length, accurately estimating duration, deducting user minute credits, and issuing signed license records.
* **Programmatic & AI Interfaces:**
  * Full REST API documented via OpenAPI (`/docs`).
  * Model Context Protocol (MCP) server operating dual transports (`stdio` for local AI desktop clients and HTTP `POST /mcp` for remote LLM integrations).
* **Test Automation:** Comprehensive `pytest` test suite covering API endpoints, web routes, MCP handlers, x402 middleware, database operations, and renderer contracts.

---

## 3. Phase 2 — Real TTS Engine & Audio Pipeline

Phase 2 replaces synthetic placeholder rendering with high-fidelity neural speech synthesis and production-grade storage infrastructure.

### Implementation Tasks
* **Production `VoiceRenderer` Subclass:**
  * Implement `NeuralVoiceRenderer` wrapping open-weights CPU/GPU TTS engines (e.g., Coqui TTS, Piper, or XTTS fine-tunes).
  * Build speaker embedding loader mapping database voice profiles to model-specific checkpoints and metadata.
  * Support streaming audio chunking for low-latency playback.
* **Object Storage Layer:**
  * Implement an abstract `StorageProvider` interface with S3 / Cloudflare R2 drivers.
  * Migrate audio samples, speaker reference embeddings, and generated voice outputs from local disk (`library-app/data/`) to cloud storage.
* **Async Job Queue:**
  * Integrate Celery or Arq worker queues backed by Redis for processing multi-minute long-form script rendering requests without holding HTTP connection threads open.
  * Add webhook notifications and polling status endpoints (`/api/v1/renders/{job_id}`).

---

## 4. Phase 3 — Production Payments, Auth & Licensing

Phase 3 hardens security, legal compliance, and financial settlement for commercial deployment.

### Implementation Tasks
* **Mainnet Payment Settlement:**
  * Connect x402 middleware to live facilitator nodes for Base Mainnet USDC verification and automatic token settlement.
  * Implement real-time balance reconciliation against on-chain transaction hashes.
* **Production Authentication & API Key Management:**
  * Replace prototype email sessions with OAuth 2.0 / Magic-Link authentication providers.
  * Add developer dashboard for generating scoped API keys (`ov_live_...`) to authorize programmatic REST and MCP rendering requests.
* **Legal Licensing Engine:**
  * Generate dynamic legal license PDFs and JSON certificates attached to rendered audio outputs, detailing scope of use, voice actor attribution, and cryptographic proof of payment.
  * Maintain immutable audit logs of all license issuances and minute deductions for voice actor royalty distribution.

---

## 5. Phase 4 — Roadmap: Multi-Speaker Dialogues & Catalogue Growth

Phase 4 introduces advanced audio creation capabilities and tools for expanding the voice catalog.

### Implementation Tasks
* **Multi-Speaker Dialogue Engine:**
  * Implement script parser supporting structured formats (e.g., Fountain, JSON, or tagged dialogue strings).
  * Build character-to-voice mapping system to assign individual catalog voices to script roles.
  * Calculate combined minute deductions across multiple voices and stitch synthesized audio segments into a seamless output file.
* **Voice Contributor Portal:**
  * Self-service portal for voice actors to submit audio recordings, complete consent agreements, and configure royalty payout wallets.
  * Automated quality validation pipeline to check background noise, audio clipping, and sample rates prior to catalog inclusion.

---

## 6. Verification & Acceptance Criteria per Phase

### Phase 1 (Completed)
- [x] Application launches via `uvicorn main:app` and initializes `library.db` automatically.
- [x] Web UI renders interactive Leaflet map filtering voices by region and language.
- [x] Web checkout stub and x402 Base Sepolia testnet endpoints accept payments and issue minute credits.
- [x] `StubWavRenderer` produces valid `.wav` file headers, deducts minutes, and records license entries.
- [x] Dual-mode MCP server (`stdio` and `POST /mcp`) executes tool calls (`list_voices`, `search_voices`, `render_script`).
- [x] All `pytest` tests pass cleanly.

### Phase 2 Acceptance Criteria
- [ ] `NeuralVoiceRenderer` synthesizes natural-sounding speech from open-weights models for catalog voices.
- [ ] Rendered `.wav` files and voice samples store and resolve directly via S3/R2 presigned URLs.
- [ ] Scripts longer than 500 characters execute asynchronously via background workers without timing out HTTP endpoints.

### Phase 3 Acceptance Criteria
- [ ] x402 headers verify live Base Mainnet USDC transactions against network facilitators.
- [ ] User registration and login function via OAuth/magic-link without local password storage.
- [ ] Developers can authenticate API requests using scoped `ov_live_` API keys.
- [ ] Every rendered asset generates a downloadable, cryptographically verifiable license certificate.

### Phase 4 Acceptance Criteria
- [ ] Multi-speaker dialogue endpoints process multi-character scripts, correctly deduct balance across used voices, and return single stitched audio files.
- [ ] Contributor portal enables new voice actors to submit consent contracts and sample data for automated catalog pipeline processing.
