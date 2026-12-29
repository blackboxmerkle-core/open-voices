# Open Voices: field-recorder-app Design Specification

## 1. Purpose

The `field-recorder-app` is the client-side data capture application within the Open Voices ecosystem. Its primary function is to collect studio-grade, consent-verified African-accented English speech samples directly from speakers across Africa's 54 countries. 

The application ensures data provenance at the point of capture. It captures raw, uncompressed audio alongside structured speaker metadata, identity attestation, and signed consent artefacts. It bundles these assets into structured ingestion packages and securely transfers them to `library-app` for validation, indexing, and inclusion in the commercial catalogue.

---

## 2. Users

The application caters to two primary user roles:

1. **Field Contributors (Speakers)**: Natural persons providing voice samples. They interact with the application to review script prompts, perform identity/liveness checks, record audio takes, grant explicit consent options, and review royalty terms.
2. **Field Operators / Collection Agents *(Proposal)***: Facilitators operating in community settings or remote locations who assist speakers with hardware setup, acoustic environment checks, and metadata entry.

---

## 3. Core Features

### 3.1 App Attestation & Identity Verification
* Executes platform integrity checks to ensure the application is running in an unmodified, attested state *(Proposal)*.
* Performs identity verification and liveness checks on the natural person before recording to prevent automated spoofing or synthetic submissions.
* Generates an identity payload containing attestation tokens and liveness verification metadata. Legal names and sensitive identity data are separated from public attributes and flagged for secure storage in `library-app`.

### 3.2 Dynamic Consent & Royalty Agreement
* Displays consent terms in clear language with granular opt-in controls for:
  * Commercial sample use (`commercial_use_allowed`)
  * AI model training (`ai_training_allowed`)
  * Voice cloning rights *(Proposal)*
  * Public attribution preferences *(Proposal)*
* Generates an immutable, cryptographically signed consent artefact containing the agreement version, timestamp, selected terms, and contributor signature.

### 3.3 Provenance & Metadata Capture
* Captures speaker provenance indicators:
  * Country of origin (`country_iso3166`)
  * Self-declared ethnic group (`ethnic_group_self`)
  * First language ISO code (`l1_iso639_3`)
  * Primary location of socialisation (`place_socialised`)
  * Self-declared gender (`gender`)
  * Age band (`age_band`)
  * Specific recording locality (`locality`)

### 3.4 Studio-Grade Audio Capture & Quality Control
* Records audio at 48 kHz / 24-bit depth in lossless WAV or FLAC format.
* Provides real-time visual input meters, clipping indicators, and background noise floor alerts *(Proposal)*.
* Performs basic local automated checks: input gain check, minimum duration verification, and local script alignment verification using an embedded lightweight ASR model *(Proposal)*.

### 3.5 Offline Queueing & Ingestion Management
* Persists recorded audio files, metadata JSON, consent artefacts, and identity payloads to an encrypted local queue when network connectivity is unavailable *(Proposal)*.
* Automatically syncs queued records to `library-app` when internet access is established, supporting chunked uploads and resume functionality for poor connectivity environments *(Proposal)*.

---

## 4. Component Architecture

The `field-recorder-app` is structured as a modular client application to maintain separation between hardware access, user workflow, local persistence, and network transport.

```
+-------------------------------------------------------------------+
|                        field-recorder-app                         |
|                                                                   |
|  +------------------------+      +-----------------------------+  |
|  | User Interface Layer   |      | Hardware & Sensor Layer     |  |
|  | - Script Reader        |      | - 48kHz/24-bit Audio Input  |  |
|  | - Metadata Entry Form  |      | - Camera / Liveness Sensor  |  |
|  | - Consent Capture UI   |      | - Device Integrity Attestation|
|  +-----------+------------+      +--------------+--------------+  |
|              |                                  |                 |
|              v                                  v                 |
|  +-------------------------------------------------------------+  |
|  | Core Application Controller                                 |  |
|  | - Session Orchestrator                                      |  |
|  | - Local Quality Gate (ASR & Clipping Check) *(Proposal)*      |  |
|  | - Consent Artefact Compiler                                 |  |
|  +-----------+----------------------------------+--------------+  |
|              |                                  |                 |
|              v                                  v                 |
|  +------------------------+      +-----------------------------+  |
|  | Encrypted Local Store  |      | Ingestion Sync Engine       |  |
|  | (SQLite / File Cache)  | ---> | (HTTPS Multipart Uploader)  |  |
|  +------------------------+      +--------------+--------------+  |
+-------------------------------------------------|-----------------+
                                                  |
                                                  | POST /api/v1/ingest
                                                  v
                                       +-----------------------+
                                       |      library-app      |
                                       +-----------------------+
```

### Module Responsibilities:
* **User Interface Layer**: Guides the contributor through identity attestation, metadata collection, consent signing, script prompting, and audio recording.
* **Hardware & Sensor Layer**: Direct interface to device audio input streams (enforcing 48 kHz / 24-bit PCM capture), camera hardware for liveness checks, and OS security hardware.
* **Core Application Controller**: Coordinates workflow stages, generates cryptographic payloads, runs lightweight local quality control checks, and structures data according to the Open Voices ingestion schema.
* **Encrypted Local Store *(Proposal)***: Provides secure offline persistence for pending ingestion packages.
* **Ingestion Sync Engine**: Handles network uploads to `library-app`, processing retry strategies and ingestion status responses.

---

## 5. Data Model

The application constructs several distinct data objects during a field session, which are consolidated into a unified `IngestionPackage` prior to upload.

### 5.1 `MetadataPayload`
Captures speaker demographics and provenance context:
```json
{
  "country_iso3166": "NG",
  "ethnic_group_self": "Yoruba",
  "l1_iso639_3": "yor",
  "place_socialised": "Lagos",
  "gender": "female",
  "age_band": "30s",
  "locality": "Lagos"
}
```

### 5.2 `ConsentPayload`
Captures explicit rights granted by the speaker and forms the signed consent record:
```json
{
  "consent_version": "1.0",
  "timestamp": "2026-11-11T10:30:00Z",
  "language": "en",
  "rights": {
    "ai_training_allowed": true,
    "commercial_use_allowed": true,
    "cloning_allowed": false,
    "attribution_requested": false
  },
  "contributor_signature": "base64_encoded_signature_blob"
}
```

### 5.3 `IdentityPayload`
Holds non-public verification telemetry:
```json
{
  "app_attestation_token": "attestation_jwt_string",
  "liveness_check_id": "live_chk_9876543210",
  "session_device_id": "dev_123456"
}
```

### 5.4 `IngestionPackage` *(Proposal)*
The complete package structure passed to the ingestion client:
* `audio_file`: Binary stream (WAV or FLAC, 48 kHz / 24-bit).
* `metadata`: JSON payload matching `MetadataPayload`.
* `consent`: JSON payload matching `ConsentPayload`.
* `identity`: JSON payload matching `IdentityPayload`.

---

## 6. Interfaces to Other Components

The `field-recorder-app` connects strictly to `library-app`. It does **not** communicate directly with `openvoices-service`.

```
+--------------------+                       +-----------------+
| field-recorder-app | -- Ingestion API ---> |   library-app   |
+--------------------+                       +-----------------+
```

### 6.1 Ingestion Interface (`field-recorder-app` $\rightarrow$ `library-app`)

The app transfers completed field packages to `library-app` using the defined Ingestion Interface contract.

* **HTTP Method & Endpoint**: `POST /api/v1/ingest` *(Proposal)*
* **Content Type**: `multipart/form-data`
* **Payload Structure**:
  1. `audio`: File upload (48 kHz / 24-bit WAV or FLAC format).
  2. `metadata`: JSON string matching `MetadataPayload`.
  3. `consent`: JSON string matching `ConsentPayload`.
  4. `identity`: JSON string matching `IdentityPayload`.

#### Expected Response Handling:
* **`201 Created`**: Payload accepted by `library-app`. Response contains assigned `sample_id` and initial processing state (`pending_qc` or `queued_for_listener_review`). The local store marks the payload as synced and purges raw identity data.
* **`400 Bad Request`**: Malformed payload or validation error (e.g., audio sample rate invalid or required metadata fields missing). The app logs the failure and alerts the operator.
* **`401 / 403 Unauthorized`**: App attestation failed or invalid API token. Upload halts.
* **`5xx Server Error` / Network Loss**: The application keeps the payload queued in local storage and schedules a retry using an exponential backoff algorithm *(Proposal)*.

---

## 7. Assumptions and Open Questions

### 7.1 Assumptions
1. **Target Hardware**: The initial prototype runs on modern mobile devices (iOS/Android) or laptop systems capable of supporting 48 kHz / 24-bit audio capture via internal or external microphone interfaces.
2. **Network Conditions**: Field recording often occurs offline; local persistent storage must securely store multiple audio recordings before internet sync is available.
3. **No Direct Service Access**: The recorder app has no interface with `openvoices-service`. All generated voice data must pass through `library-app` validation before becoming accessible to consumer-facing services.
4. **Privacy Isolation**: Personally identifiable information (PII) captured during identity verification remains in `IdentityPayload` and is never exposed in the public `VoiceSample` catalog parameters.

### 7.2 Open Questions
1. **On-Device Cryptographic Signature Standard**: What specific cryptographic signing scheme should be used on-device to lock the `ConsentPayload` prior to network upload? *(Proposal: Ed25519 key pair generated per app instance)*.
2. **Real-Time ASR Engine Scope**: Will the prototype execute local on-device ASR verification for prompt reading accuracy, or relying entirely on server-side checks in `library-app`?
3. **External Audio Interface Calibration**: How will the app detect and calibrate gain settings for external directional microphones used by field operators to ensure standardized -23 LUFS levels post-ingestion?
