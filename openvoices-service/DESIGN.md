# Open Voices: `openvoices-service` Design Document

## 1. Purpose

`openvoices-service` is the execution, script generation, audio synthesis, and monetisation engine of the Open Voices ecosystem. It provides Model Context Protocol (MCP) tool interfaces and RESTful APIs that enable application developers, content creators, and autonomous AI agents to synthesise multi-speaker spoken dialogue using consent-verified, African-accented English voice samples.

The service operates in two distinct execution modes:
1. **Prompted Mode**: Takes a natural language text prompt, uses a Large Language Model (LLM) to generate a structured dialogue script, matches specified character profiles to rights-cleared voice samples, and synthesises the final audio output.
2. **Pure Play Render Mode**: Takes an explicit pre-authored dialogue script and target character profiles, resolves the required voice samples, and synthesises the audio output directly.

To enforce commercial licensing and automated settlement, `openvoices-service` integrates the x402 protocol to process micropayments in USDC on the Base network (Layer 2) *(Proposal)*.

---

## 2. Users

The primary users and client systems of `openvoices-service` include:
* **AI & Speech Application Developers**: Engineers building conversational agents, voiceover tools, or localisation pipelines requiring consent-verified African English accents.
* **Content Creators & Podcasters**: Media producers generating scripted narrative audio or multi-speaker podcast segments requiring authentic regional voices.
* **Game & Film Localisation Teams**: Sound designers matching spoken dialogue to specific geographic and ethnic community profiles.
* **Autonomous AI Agents (via MCP)**: AI agents connecting over the Model Context Protocol to query the voice catalogue, draft dialogue scripts, and pay for rendered speech programmatically.

---

## 3. Core Features

### 3.1 Prompted Dialogue Generation and Synthesis
* Accepts a natural language prompt describing the conversation context alongside an array of target character profiles.
* Employs an LLM to generate a turn-by-turn `DialogueScript` formatted as structured JSON.
* Queries `library-app` to match character requirements (`country`, `ethnic_group`, `gender`, `age_band`) against verified `VoiceSample` records.
* Synthesises turn-by-turn audio and composites the output into a single master audio file.

### 3.2 Pure Play Dialogue Rendering
* Accepts an explicit `DialogueScript` payload and associated `CharacterProfile` mapping, bypassing script generation.
* Resolves specified `VoiceSample` UUIDs or matching metadata criteria via `library-app`.
* Renders turn-by-turn audio and stitches the resulting segments into a cohesive audio recording.

### 3.3 Model Context Protocol (MCP) Server Interface
* Implements an MCP server interface *(Proposal)* exposing tools and resources for LLM agents to:
  * Search the Open Voices catalogue by country, ethnic group, gender, and age band.
  * Submit prompted or pure play dialogue render jobs.
  * Retrieve job execution status and master audio download URLs.

### 3.4 x402 Micropayments in USDC on Base Network
* Enforces `HTTP 402 Payment Required` middleware across rendering endpoints.
* Generates payment challenges detailing price in USDC, recipient Base wallet address, and transaction context identifiers.
* Verifies on-chain Base transaction proofs or signed `X-402-Payment` headers before triggering synthesis workflows *(Proposal)*.

### 3.5 Catalogue Rights Verification
* Interfaces with `library-app` to ensure selected samples have `commercial_use_allowed = true` and `ai_training_allowed = true` flags where required by the buyer's usage context.

---

## 4. Architecture

### 4.1 Component Diagram & Subcomponents

```
+-------------------------------------------------------------------------+
|                          openvoices-service                             |
|                                                                         |
|  +--------------------+   +---------------------+   +----------------+  |
|  |  REST & MCP Gateway|   |  x402 Payment Engine |   | LLM Dialogue   |  |
|  |  (HTTP / JSON-RPC) |   |  (Base L2 / USDC)   |   | Generator      |  |
|  +---------+----------+   +----------+----------+   +-------+--------+  |
|            |                         |                      |           |
|            +-------------------------+----------------------+           |
|                                      |                                  |
|                         +------------v------------+                     |
|                         |  Voice Matcher &        |                     |
|                         |  Catalogue Resolver     |                     |
|                         +------------+------------+                     |
|                                      |                                  |
|                         +------------v------------+                     |
|                         |  Audio Synthesis &      |                     |
|                         |  Compositing Engine     |                     |
|                         +-------------------------+                     |
+--------------------------------------|----------------------------------+
                                       |
                         Catalogue Query API (GET /api/v1/samples/search)
                                       v
                             +------------------+
                             |   library-app    |
                             +------------------+
```

### 4.2 Subcomponent Responsibilities
* **REST & MCP Gateway**: Handles HTTP routing, JSON-RPC MCP tool invocations, request validation, and response serialization.
* **x402 Payment Engine**: Intercepts requests, calculates required USDC payment based on dialogue length or turns *(Proposal)*, issues payment challenges, and verifies Base L2 settlement proofs.
* **LLM Dialogue Generator**: Prompts the underlying LLM to generate turn-by-turn dialogue matching the requested schema.
* **Voice Matcher & Catalogue Resolver**: Sends requests to `library-app` over the Catalogue Query API (`GET /api/v1/samples/search`) to map target character metadata to concrete `VoiceSample` records and underlying audio binaries.
* **Audio Synthesis & Compositing Engine**: Synthesises speech for each turn, normalises master composite audio to EBU R128 standards (−23 LUFS), and embeds output metadata.

---

## 5. Data Model

### 5.1 Internal Data Entities

#### `RenderJob` *(Proposal)*
Tracks execution state, payment status, and audio outputs.
* `job_id`: UUID (Primary key)
* `mode`: String (`prompted` | `pure_play`)
* `status`: String (`pending_payment` | `scripting` | `resolving_voices` | `rendering` | `completed` | `failed`)
* `prompt`: Optional String
* `script`: `DialogueScript`
* `characters`: Array of `CharacterProfile`
* `payment_context_id`: UUID
* `price_usdc`: Decimal
* `tx_hash`: Optional String (Base transaction hash)
* `output_audio_uri`: Optional String
* `created_at`: Timestamp

#### `PaymentChallenge` *(Proposal)*
Data returned in `402 Payment Required` headers or body payloads.
* `payment_context_id`: UUID
* `price_usdc`: Decimal
* `pay_to_address`: String (Base recipient address)
* `chain_id`: Integer (Base mainnet / testnet chain identifier)
* `expires_at`: Timestamp

---

## 6. Interfaces to the Other Two Components

`openvoices-service` interacts directly with `library-app` and operates downstream from `field-recorder-app`.

```
+---------------------+    Ingestion API    +-----------------+
| field-recorder-app  | ------------------> |   library-app   |
+---------------------+                     +-----------------+
                                                     ^
                                 Catalogue Query API |
                                                     v
+---------------------+    Service API      +-----------------+
|   Client / Consumer | ------------------> | openvoices-svc  |
+---------------------+                     +-----------------+
```

### 6.1 Interface to `library-app` (Catalogue Query API)
* **Endpoint**: `GET /api/v1/samples/search` *(Proposal)*
* **Purpose**: `openvoices-service` queries `library-app` to resolve `CharacterProfile` criteria into specific, consent-verified `VoiceSample` records.
* **Query Parameters**:
  * `ethnic_group`: Matches `ethnic_group_self`
  * `country`: Matches `country_iso3166`
  * `gender`: Matches `gender`
  * `age_band`: Matches `age_band`
  * `ai_training_allowed`: `true`
  * `commercial_use_allowed`: `true`
* **Response Payload**: Array of matching `VoiceSample` records containing `sample_id`, `public_code`, rights flags, and audio resource URIs.

### 6.2 Interface to `field-recorder-app`
`openvoices-service` does not communicate directly with `field-recorder-app`. `field-recorder-app` ingests verified voice samples into `library-app`. `openvoices-service` consumes those samples exclusively through `library-app`.

### 6.3 External Service API Contracts

#### Prompted Execution Endpoint
* **Endpoint**: `POST /v1/generate-and-render` *(Proposal)*
* **Headers**: `X-402-Payment` (optional on initial challenge request)
* **Request Payload**:
  ```json
  {
    "prompt": "A discussion on agricultural innovation in West Africa.",
    "characters": [
      {
        "character_id": "speaker_1",
        "matching_criteria": {
          "country": "NG",
          "ethnic_group": "Yoruba",
          "gender": "female",
          "age_band": "30s"
        }
      }
    ]
  }
  ```

#### Pure Play Render Endpoint
* **Endpoint**: `POST /v1/render` *(Proposal)*
* **Headers**: `X-402-Payment` (optional on initial challenge request)
* **Request Payload**:
  ```json
  {
    "script": {
      "turns": [
        {
          "character_id": "speaker_1",
          "text": "Welcome to today's dialogue on regional trade."
        }
      ]
    },
    "characters": [
      {
        "character_id": "speaker_1",
        "target_sample_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
      }
    ]
  }
  ```

---

## 7. Assumptions and Open Questions

### 7.1 Assumptions
1. **TTS Engine Model Integration**: `openvoices-service` assumes access to an underlying multi-speaker accent-adaptable TTS engine capable of using reference audio samples resolved from `library-app` *(Assumption)*.
2. **x402 Protocol Specification**: Payment validation relies on standardized `HTTP 402` headers with lightweight verification via a Base L2 RPC node *(Assumption)*.
3. **Mastering Standards**: Audio outputs are compiled as lossless WAV or FLAC and normalised to EBU R128 standards (−23 LUFS) as described in system specifications *(Assumption)*.
4. **Catalogue Availability**: `library-app` provides low-latency REST endpoints to query and download audio assets *(Assumption)*.

### 7.2 Open Questions
1. **Asynchronous Processing vs Synchronous Timeout**: Should long multi-speaker scripts be processed synchronously or converted into an asynchronous polling model for prototype builds? *(Proposal for prototype: synchronous HTTP processing with a 60-second execution cap)*.
2. **USDC Fee Structure**: Should micropayment pricing be calculated per dialogue turn, per total text character count, or per second of rendered audio? *(Proposal for prototype: flat fee in USDC per rendered dialogue turn)*.
3. **Fallback Matching Strategy**: If `library-app` returns zero exact matches for a specified `ethnic_group_self` query, how should the service degrade gracefully? *(Proposal for prototype: fall back to broad country-level matching with a warning tag in the response)*.
