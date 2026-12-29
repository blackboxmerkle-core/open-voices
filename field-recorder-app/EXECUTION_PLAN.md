# Open Voices: field-recorder-app Execution Plan

## 1. Overview

The `field-recorder-app` is the client-side data capture tool for the Open Voices ecosystem. Its role is to capture consent-verified, studio-grade (48 kHz / 24-bit) African-accented English speech samples across Africa's 54 countries. Along with uncompressed audio, the app records structured provenance metadata, liveness identity attestation, and cryptographically signed consent records.

This execution plan outlines the phased development of the prototype `field-recorder-app`. The objective is to produce a functional client application capable of guiding field operators and contributors through session setup, performing local quality checks, persisting audio and metadata offline, and reliably syncing completed payloads to `library-app` via the `POST /api/v1/ingest` interface contract.

---

## 2. Phased Prototype Milestones

```
+-----------------------------------------------------------------------------------+
|                            PHASED EXECUTION ROADMAP                               |
+-----------------------------------------------------------------------------------+
|  Phase 1: Core Audio Capture & Metadata Interface                                 |
|  - 48 kHz / 24-bit recording pipeline & real-time input metering                  |
|  - Structured metadata collection form & validation engine                        |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|  Phase 2: Consent Management & Identity Attestation                               |
|  - Granular rights UI & dynamic consent artefact compiler                         |
|  - On-device cryptographic signing & basic liveness attestation                   |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|  Phase 3: Offline Persistence & Ingestion Sync Engine                             |
|  - Encrypted local queue for offline recording sessions                           |
|  - Ingestion client targeting POST /api/v1/ingest with exponential retry strategy |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|  Phase 4: End-to-End Integration & Local Quality Gates                            |
|  - Integration testing with library-app staging environment                       |
|  - On-device local quality controls (gain, noise floor, basic script alignment)   |
+-----------------------------------------------------------------------------------+
```

### Phase 1: Core Audio Capture & Metadata Interface
This phase establishes the foundational recording and metadata capture components. It ensures the application enforces the project's audio quality constraints and provenance standards at capture.

#### Tasks:
1. **Audio Capture Subsystem Integration**:
   * Implement hardware audio stream initialization enforcing 48 kHz sampling rate and 24-bit depth in PCM uncompressed WAV or FLAC formats.
   * Build real-time input level meters, clipping warning indicators, and background noise floor monitors *(Proposal)*.
2. **Metadata Capture Interface**:
   * Construct UI input forms for speaker demographic and provenance attributes: `country_iso3166`, `ethnic_group_self`, `l1_iso639_3`, `place_socialised`, `gender`, `age_band`, and `locality`.
   * Implement input validation against standard ISO codes (ISO 3166-1 alpha-2 for countries and ISO 639-3 for first languages).
3. **Data Serialization**:
   * Implement the `MetadataPayload` JSON builder matching the specification.

#### Acceptance Criteria:
* The audio capture engine records studio-grade audio strictly formatted at 48 kHz / 24-bit depth without frame drops or clipping.
* Input metadata forms block invalid or missing entries (e.g. non-standard ISO 639-3 language codes).
* Validated session parameters correctly serialize into a standardized `MetadataPayload` JSON object.

---

### Phase 2: Consent Management & Identity Attestation
This phase integrates contributor protection, identity attestation, and dynamic consent record generation into the recording workflow.

#### Tasks:
1. **Dynamic Consent UI**:
   * Implement screens presenting terms of use in plain language with explicit opt-in controls for `commercial_use_allowed`, `ai_training_allowed`, voice cloning rights, and attribution preferences *(Proposal)*.
2. **Consent Artefact Generation**:
   * Construct the `ConsentPayload` compiler to assemble selected rights, agreement version string, language code, and ISO timestamp.
   * Integrate an on-device digital signature capture component *(Proposal: Ed25519 signature scheme)* to bind contributor signatures to the consent payload.
3. **Identity Attestation Integration**:
   * Implement mock identity and liveness check routines to generate `IdentityPayload` parameters (`app_attestation_token`, `liveness_check_id`, `session_device_id`).
   * Ensure strict isolation between identity telemetry and public catalog metadata objects.

#### Acceptance Criteria:
* The user interface mandates contributor interaction for each explicit rights option before unlocking the recording sequence.
* A valid `ConsentPayload` is generated containing ISO timestamp, agreement version, individual rights flags, and cryptographic signature.
* Personal identification telemetry (`IdentityPayload`) is strictly isolated from `MetadataPayload` objects.

---

### Phase 3: Offline Persistence & Ingestion Sync Engine
This phase enables field operations in low-bandwidth or offline environments by providing secure local storage and an background sync worker.

#### Tasks:
1. **Local Persistent Storage Engine**:
   * Implement an encrypted local queue database (e.g., SQLite with encryption or encrypted filesystem store *(Proposal)*) to persist completed session packages.
2. **Package Assembler**:
   * Build an ingestion packager that combines the audio recording stream, `MetadataPayload`, `ConsentPayload`, and `IdentityPayload` into a unified `IngestionPackage`.
3. **Network Ingestion Sync Worker**:
   * Construct an HTTP multipart uploader targeting the `library-app` ingestion endpoint (`POST /api/v1/ingest`).
   * Implement network state monitoring, retry policies using exponential backoff, and chunked upload capabilities for poor connections *(Proposal)*.
   * Handle server responses (`201 Created`, `400 Bad Request`, `401/403 Unauthorized`, `5xx Server Error`).

#### Acceptance Criteria:
* Recording sessions completed without network connectivity store safely in the encrypted local storage queue.
* The synchronization worker automatically detects network connection, transmits pending packages to `POST /api/v1/ingest`, and handles HTTP `201 Created` responses by purging local storage copies.
* Retries execute with exponential backoff on transient network failures without duplicating package transmissions.

---

### Phase 4: End-to-End Integration & Local Quality Gates
This phase validates the application against the `library-app` staging service and incorporates pre-ingestion automated quality checks.

#### Tasks:
1. **Local Quality Gate Subsystem**:
   * Implement automated local pre-upload checks: audio duration limits, average gain checks, clipping detection, and lightweight local ASR alignment checks *(Proposal)*.
   * Flag failing takes to the field operator before saving to the upload queue.
2. **Integration Verification**:
   * Execute end-to-end integration tests connecting `field-recorder-app` to a `library-app` sandbox instance.
   * Verify ingestion payload validation, database indexing, and sample creation within `library-app`.
3. **Error Handling & Operator Feedback**:
   * Provide actionable user feedback in the UI for server rejection codes (e.g. invalid sample rate error responses).

#### Acceptance Criteria:
* Takes failing local quality thresholds (e.g. severe clipping or incorrect audio format) are flagged and blocked from ingestion queuing.
* Completed field sessions transmit end-to-end to `library-app`, resulting in an indexed record and an assigned internal `sample_id`.

---

## 3. Dependencies

```
+------------------------+      POST /api/v1/ingest      +-------------------+
|   field-recorder-app   | ----------------------------> |    library-app    |
+------------------------+                               +-------------------+
            |                                                      |
            | (Schema Consistency)                                 | (Catalogue Query)
            v                                                      v
+------------------------------------------------------------------------------------+
|                                 openvoices-service                                 |
+------------------------------------------------------------------------------------+
```

### Dependencies on `library-app`:
1. **Ingestion Interface Availability**: `field-recorder-app` relies directly on `library-app` exposing the `POST /api/v1/ingest` endpoint accepting `multipart/form-data`.
2. **Ingestion Schema Contract**: Field package payloads must strictly conform to `library-app` parsing rules for metadata keys (`country_iso3166`, `ethnic_group_self`, `l1_iso639_3`, `place_socialised`, `gender`, `age_band`).
3. **Authentication & Attestation Verification**: `library-app` must supply test endpoints and token verification keys for authenticating `app_attestation_token` headers.

### Indirect Dependencies on `openvoices-service`:
* **Data Model Consistency**: While `field-recorder-app` has no direct API communication with `openvoices-service`, all metadata generated by the recorder app must directly map to the `VoiceSample` entity consumed by `openvoices-service` during voice search (`GET /api/v1/samples/search`).

### Technical & Platform Dependencies:
1. **Hardware Audio Frameworks**: Access to host platform audio interfaces supporting raw 48 kHz / 24-bit PCM stream capture.
2. **Secure Local Storage**: Platform native encrypted storage primitives (e.g. Encrypted SQLite / Keychain primitives *(Proposal)*).
3. **Cryptographic Libraries**: Standard cryptographic implementation libraries for generating local Ed25519 signing keypairs and generating digital signatures for `ConsentPayload` *(Proposal)*.

---

## 4. Risks and Mitigations

| Risk | Impact | Likelihood | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Hardware Audio Inconsistency**: Client device sound hardware fails to capture at mandatory 48 kHz / 24-bit specification. | High | Medium | Execute hardware capability checks at session start. Block recording and alert operator if native 48 kHz / 24-bit capture is unsupported *(Proposal)*. |
| **Data Loss via Network Interruption**: Loss of connectivity during multi-part upload leads to corrupted or missing field session records. | High | High | Implement atomic local queueing. Maintain payload locally until `library-app` returns explicit HTTP `201 Created` status code confirming receipt. |
| **Schema Mismatch with `library-app`**: Key updates in `library-app` ingestion parser cause recorder payload rejections (`400 Bad Request`). | High | Medium | Maintain shared JSON schema definitions across component repositories. Run automated end-to-end contract validation tests in CI pipelines. |
| **PII Contamination in Catalog**: Contributor identity data (`IdentityPayload`) accidentally leaks into public metadata fields (`MetadataPayload`). | High | Low | Enforce isolation in code: separate serialisation layers, explicit unit test coverage verifying `MetadataPayload` structural boundary, and server-side ingestion sanitisation in `library-app`. |
| **Local Storage Exhaustion**: Continuous offline field recording fills device storage before internet sync is available. | Medium | Medium | Provide dynamic storage capacity indicators within the UI. Flag low-disk warnings and pause session initialization when available storage drops below defined safety limits *(Proposal)*. |
