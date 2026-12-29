# Open Voices: `openvoices-service` Execution Plan

## 1. Overview

This execution plan outlines the phased development roadmap for the prototype implementation of `openvoices-service`. The service acts as the execution, dialogue generation, audio synthesis, and monetisation engine of the Open Voices platform. It enables application developers, content creators, and autonomous AI agents to synthesise multi-speaker dialogue in consent-verified, African-accented English.

The scope of this prototype plan covers four core operational capabilities:
1. **Prompted Mode**: Generating turn-by-turn dialogue scripts from text prompts using an LLM, matching character profiles against rights-cleared voice samples, and synthesising audio outputs.
2. **Pure Play Render Mode**: Rendering explicitly provided dialogue scripts using mapped voice profiles directly.
3. **Model Context Protocol (MCP) Server**: Exposing catalogue discovery and audio rendering capabilities to autonomous agents *(Proposal)*.
4. **x402 Micropayment Engine**: Enforcing payment authorization in USDC on the Base Layer 2 network prior to service execution *(Proposal)*.

---

## 2. Phased Prototype Milestones

```
+-----------------------------------------------------------------------------------+
|                               PHASED MILESTONES                                  |
|                                                                                   |
|  +------------------------+      +------------------------+                       |
|  | Milestone 1:           | ---> | Milestone 2:           |                       |
|  | Core Scaffolding &     |      | Catalogue Resolver &   |                       |
|  | Mock Rendering Pipeline|      | LLM Dialogue Engine    |                       |
|  +------------------------+      +------------------------+                       |
|                                              |                                    |
|                                              v                                    |
|  +------------------------+      +------------------------+                       |
|  | Milestone 4:           | <--- | Milestone 3:           |                       |
|  | MCP Server Interface & |      | x402 USDC Settlement   |                       |
|  | Master Audio Compositing|      | Engine on Base L2      |                       |
|  +------------------------+      +------------------------+                       |
+-----------------------------------------------------------------------------------+
```

### Milestone 1: Core Scaffolding & Mock Rendering Pipeline
**Goal**: Establish the core service project structure, define API endpoints, introduce data entity validation schemas, and construct a functional mock rendering pipeline.

* **Tasks**:
  * Set up the Web server framework and define standard HTTP endpoints for `POST /v1/render` and `POST /v1/generate-and-render` *(Proposal)*.
  * Implement data validation models for standard system entities (`VoiceSample`, `CharacterProfile`, `DialogueScript`, `RenderJob`) *(Proposal)*.
  * Create a stubbed synthesis engine that accepts input turns and generates mock WAV output files normalised to standard audio levels *(Proposal)*.
  * Implement initial unit test suite covering schema validation and endpoint error handling.
* **Acceptance Criteria**:
  * `POST /v1/render` accepts valid `DialogueScript` payloads and returns `200 OK` with a downloadable mock WAV audio file.
  * Requests with malformed JSON payloads trigger appropriate `400 Bad Request` validation errors.
  * Internal execution states (`pending`, `rendering`, `completed`) update correctly in state tracking objects *(Proposal)*.

### Milestone 2: Catalogue Resolver & LLM Dialogue Engine Integration
**Goal**: Connect `openvoices-service` to `library-app` to resolve target voice metadata and integrate an LLM provider for prompted dialogue generation.

* **Tasks**:
  * Build the HTTP client module to interface with `library-app` via the Catalogue Query API (`GET /api/v1/samples/search`) *(Proposal)*.
  * Implement character resolution logic matching `CharacterProfile` criteria (`country`, `ethnic_group`, `gender`, `age_band`) to concrete `VoiceSample` UUIDs.
  * Implement fallback matching logic when exact ethnic group queries yield zero catalogue hits *(Proposal)*.
  * Integrate the LLM prompt generator to construct structured JSON `DialogueScript` arrays from natural language input prompts.
  * Construct full request orchestration for Prompted Mode (`prompt` $\rightarrow$ LLM $\rightarrow$ `DialogueScript` $\rightarrow$ `library-app` lookup $\rightarrow$ synthesis).
* **Acceptance Criteria**:
  * `POST /v1/generate-and-render` successfully converts natural language text prompts into valid multi-turn `DialogueScript` structures.
  * Catalogue query requests correctly append required metadata flags (`ai_training_allowed=true`, `commercial_use_allowed=true`).
  * Resolves matching voice sample URIs from `library-app` and passes valid audio references to the synthesis pipeline.

### Milestone 3: x402 USDC Settlement Engine on Base L2
**Goal**: Integrate x402 protocol middleware to mandate cryptographic transaction verification on the Base L2 network before fulfilling render requests.

* **Tasks**:
  * Build the `x402` payment challenge middleware for `openvoices-service` endpoints *(Proposal)*.
  * Implement dynamic price calculation logic based on dialogue turn counts or character length *(Proposal)*.
  * Integrate a Base L2 RPC client to verify transaction signatures, recipient addresses, and USDC transfers on-chain *(Proposal)*.
  * Implement payment session caching to prevent transaction replay attacks *(Proposal)*.
* **Acceptance Criteria**:
  * Unauthenticated or unpaid calls to `/v1/render` or `/v1/generate-and-render` trigger an `HTTP 402 Payment Required` response containing a complete `PaymentChallenge` payload *(Proposal)*.
  * Requests supplied with a valid `X-402-Payment` header containing confirmed Base transaction proofs pass middleware verification and trigger execution *(Proposal)*.
  * Invalid or already spent transaction proofs are rejected with `402 Payment Required` or `403 Forbidden`.

### Milestone 4: MCP Server Interface & Master Audio Compositing
**Goal**: Expose service capability through a Model Context Protocol (MCP) server for AI agent integration and complete studio-grade master audio compositing.

* **Tasks**:
  * Implement an MCP server interface exposing tools (`search_catalogue`, `render_dialogue`, `generate_and_render`) for autonomous agents *(Proposal)*.
  * Implement the multi-speaker audio compositing engine, joining turn-by-turn synthesised clips with configurable crossfades and silence padding *(Proposal)*.
  * Integrate EBU R128 audio normalisation filters (−23 LUFS master output standard) *(Assumption)*.
  * Perform end-to-end integration tests involving MCP clients, `library-app` endpoints, Base payment settlement, and master audio generation.
* **Acceptance Criteria**:
  * External MCP agents can query catalogue availability and issue render commands over standard MCP transport protocols *(Proposal)*.
  * Rendered multi-speaker audio tracks are composited into seamless, studio-grade WAV/FLAC files meeting EBU R128 loudness requirements (−23 LUFS) *(Assumption)*.
  * Full workflow test (Prompt $\rightarrow$ Payment Challenge $\rightarrow$ Base Settlement $\rightarrow$ Dialogue Generation $\rightarrow$ Sample Lookup $\rightarrow$ Composited Audio Download) completes successfully end-to-end.

---

## 3. Dependencies

### 3.1 Dependencies on `library-app`
* **Catalogue Query API (`GET /api/v1/samples/search`)**: Must be operational to allow `openvoices-service` to filter samples by `ethnic_group`, `country`, `gender`, `age_band`, `ai_training_allowed`, and `commercial_use_allowed`.
* **Sample Binary Access**: `library-app` must serve or expose direct download URIs for verified audio reference files required by the speech synthesis engine *(Assumption)*.
* **Rights Flags**: `library-app` must maintain immutable consent and licensing records associated with every `sample_id`.

### 3.2 Dependencies on `field-recorder-app`
* `openvoices-service` has no direct API runtime dependency on `field-recorder-app`. However, it relies on `field-recorder-app` to ingest consent-verified, studio-quality voice audio and identity metadata into `library-app` upstream.

### 3.3 Infrastructure & Third-Party Dependencies
* **Base Layer 2 RPC Infrastructure**: High-availability RPC node access to query Base on-chain state and confirm USDC transfer events *(Proposal)*.
* **LLM Provider API**: External LLM endpoint for structured text generation in Prompted Mode *(Assumption)*.
* **Speech Synthesis Engine**: Underlying accent-adaptable TTS engine capable of synthesising speech given input text and reference voice samples *(Assumption)*.

---

## 4. Risks and Mitigations

| Risk | Impact | Mitigation Strategy |
| :--- | :--- | :--- |
| **Base RPC Latency / Congestion** <br> On-chain verification of x402 payment headers may experience latency during high Base network traffic. | Medium (Increased HTTP request response times) | Implement connection pooling, fast L2 RPC fallbacks, and optimistic local caching of verified transaction hashes *(Proposal)*. |
| **Catalogue Scarcity** <br> `library-app` returns zero exact matches for requested `ethnic_group_self` criteria. | High (Render pipeline fails to assign voice) | Implement a standard fallback hierarchy: degrade from specific ethnic group match to broad country-level match (`country_iso3166`), appending a non-blocking warning flag to the response payload *(Proposal)*. |
| **Malformed LLM Output** <br> LLM generates invalid JSON or fails to strictly adhere to the `DialogueScript` schema during Prompted Mode. | Medium (Prompted generation execution error) | Enforce JSON mode / structured schema output on the LLM API call. Implement a retry mechanism with explicit schema feedback if validation fails *(Proposal)*. |
| **Audio Compositing Clipping / Level Mismatch** <br> Multi-speaker turn stitching produces unnatural gain jumps or clipping between speech turns. | Low (Sub-standard audio quality output) | Run all rendered audio segments through an automated digital signal processing pipeline that normalises outputs to EBU R128 (−23 LUFS) standards prior to final concatenation *(Assumption)*. |
