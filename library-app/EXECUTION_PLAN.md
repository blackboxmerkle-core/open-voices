# Open Voices: `library-app` Prototype Execution Plan

## 1. Overview

The `library-app` component serves as the server-hosted backend, central repository, and catalogue management platform for the Open Voices ecosystem. It bridges field ingestion from `field-recorder-app` and automated catalogue querying by `openvoices-service`.

This execution plan details the phased technical roadmap for building the initial `library-app` prototype. The objective of the prototype is to establish a robust backend infrastructure capable of handling multipart audio ingestion, isolating sensitive Personally Identifiable Information (PII), processing raw audio into studio-standard master files (EBU R128 normalised at −23 LUFS), indexing structured metadata, and exposing a rights-aware catalogue search API to downstream services.

All milestones, schedules, technology selections, and execution strategies outlined in this document are framed specifically for the prototype phase.

---

## 2. Phased Prototype Milestones

The prototype implementation is structured into five sequential phases over a target ten-week timeline *(Proposal)*.

```
+-----------------------------------------------------------------------------------+
|                           PHASED EXECUTION TIMELINE                               |
|                                                                                   |
|  Phase 1: Environment Setup & Core Data Architecture (Weeks 1–2)                  |
|  [===================>]                                                           |
|                                                                                   |
|  Phase 2: Ingestion Engine & Audio Pipeline (Weeks 3–4)                           |
|                       [===================>]                                      |
|                                                                                   |
|  Phase 3: Identity Segregation & Authenticity Verification (Weeks 5–6)             |
|                                            [===================>]                 |
|                                                                                   |
|  Phase 4: Catalogue Query API & C2PA Credentials (Weeks 7–8)                      |
|                                                         [===================>]    |
|                                                                                   |
|  Phase 5: System Integration & End-to-End Validation (Weeks 9–10)                 |
|                                                                      [==========>]|
+-----------------------------------------------------------------------------------+
```

### Phase 1: Environment Setup & Core Data Architecture (Weeks 1–2) *(Proposal)*
Focuses on scaffolding the core server application, setting up database instances, creating storage containers, and defining schema migrations.

* **Tasks**:
  1. Initialize server repository using Python FastAPI or Node.js framework *(Proposal)*.
  2. Implement database schemas for `VoiceSample` and `ConsentArtefact` in PostgreSQL *(Proposal)* based on the Shared Interface Contract.
  3. Set up a separate, encrypted database schema for the `SpeakerIdentity` PII vault.
  4. Configure Object Storage buckets (e.g. AWS S3 or MinIO) for raw uploads, normalised masters, and consent artefacts *(Proposal)*.
  5. Build baseline HTTP health check and configuration verification endpoints.
* **Acceptance Criteria**:
  * Database migrations run cleanly and generate isolated tables for public catalogue data and restricted PII.
  * Application server passes health check tests and connects securely to PostgreSQL and Object Storage.
  * PII vault access is restricted to dedicated service credentials separate from the main catalogue querying role.

### Phase 2: Ingestion Engine & Audio Pipeline (Weeks 3–4) *(Proposal)*
Establishes the ingestion API endpoint to receive captures from `field-recorder-app` and executes asynchronous audio processing.

* **Tasks**:
  1. Implement `POST /api/v1/ingest` supporting multipart payloads (`audio`, `metadata`, `consent`, `identity`).
  2. Integrate an asynchronous task queue (e.g. Celery with Redis or BullMQ) *(Proposal)* to handle post-ingestion processing.
  3. Implement EBU R128 audio loudness normalisation worker targeting −23 LUFS using `ffmpeg` or `sox` libraries *(Proposal)*.
  4. Build public BCP 47 code generator following the format `en-{ISO3166}-{x}-{l1slug}-{sex}-{ageband}-{locality}-{yyyymmdd}-{seq}` alongside internal immutable UUID generation.
* **Acceptance Criteria**:
  * Successful ingestion requests respond with `201 Created` and return a valid `sample_id` and `public_code`.
  * Uploaded audio files are automatically normalised to −23 LUFS and stored as lossless 48 kHz / 24-bit WAV or FLAC files.
  * Ingestion background worker updates database record status upon completing audio processing.

### Phase 3: Identity Segregation & Authenticity Verification (Weeks 5–6) *(Proposal)*
Implements PII isolation logic, consent tracking, and automated verification checks.

* **Tasks**:
  1. Route submitted legal names, liveness tokens, and ID check results directly into the encrypted PII vault without exposing them to the public schema.
  2. Create verification pipeline worker for speaker embedding extraction to identify duplicate submissions.
  3. Implement basic ASR script alignment worker to ensure spoken audio matches prescribed text.
  4. Build authenticity grading service to assign initial grades (e.g., `A1_VERIFIED`) based on identity and verification outputs.
* **Acceptance Criteria**:
  * PII data is written exclusively to the restricted PII vault and cannot be returned by any public catalog API endpoint.
  * Samples flagged with duplicate speaker embeddings or failed script alignment are marked for administrative review.
  * `authenticity_grade` is correctly calculated and associated with the `VoiceSample` record.

### Phase 4: Catalogue Query API & C2PA Credentials (Weeks 7–8) *(Proposal)*
Exposes search capabilities for downstream clients (`openvoices-service`) and embeds provenance credentials.

* **Tasks**:
  1. Implement `GET /api/v1/samples/search` supporting filters: `country`, `ethnic_group`, `gender`, `age_band`, `ai_training_allowed`, `commercial_use_allowed`.
  2. Implement short-lived pre-signed URL generation for downloading master audio assets.
  3. Integrate basic C2PA metadata tagging into exported master files, including licence ID and origin attestations.
  4. Build watermarked audio preview generator for web browsing *(Proposal)*.
* **Acceptance Criteria**:
  * `GET /api/v1/samples/search` correctly filters results based on demographic and explicit rights flags (`ai_training_allowed=true`, `commercial_use_allowed=true`).
  * API responses provide temporary pre-signed S3 download URIs for authorised requests.
  * Generated files contain basic C2PA Content Credentials.

### Phase 5: System Integration & End-to-End Validation (Weeks 9–10) *(Proposal)*
Validates full ecosystem interoperability between `field-recorder-app`, `library-app`, and `openvoices-service`.

* **Tasks**:
  1. Conduct end-to-end ingestion test using `field-recorder-app` test payload submissions.
  2. Validate query and fetch pipeline using `openvoices-service` automated requests.
  3. Conduct security audit verifying zero leakage of identity PII across public API paths.
  4. Finalise prototype documentation and API spec validation against the Shared Interface Contract.
* **Acceptance Criteria**:
  * Complete lifecycle test succeeds: payload ingested from field recorder $\rightarrow$ normalised and indexed by `library-app` $\rightarrow$ retrieved by `openvoices-service`.
  * Security check confirms zero exposure of speaker identity PII in search responses or standard logs.

---

## 3. Dependencies

### 3.1 Dependencies on Other Components

1. **`field-recorder-app` (Ingestion Source)**:
   * **Payload Contract Compliance**: `library-app` depends on `field-recorder-app` to supply properly formatted multipart submissions to `POST /api/v1/ingest`, containing lossless audio, demographic metadata (`ethnic_group_self`, `l1_iso639_3`, `place_socialised`, `gender`, `age_band`), signed consent documentation, and app liveness attestations.
   * **Timing**: API contract schemas for `/api/v1/ingest` must be locked in Phase 1 before Phase 2 integration begins.

2. **`openvoices-service` (Service Consumer)**:
   * **Query Interface Standard**: `openvoices-service` relies on `library-app` to provide accurate catalogue filtering via `GET /api/v1/samples/search` to fulfill its Prompted and Pure Play Render modes.
   * **Rights Enforcement**: `openvoices-service` depends on `library-app` returning explicit rights flags (`ai_training_allowed`, `commercial_use_allowed`) to ensure downstream generation compliance.
   * **Timing**: Search API endpoints must be finalised in Phase 4 for Phase 5 integration testing.

```
+---------------------+     POST /api/v1/ingest     +-----------------+
| field-recorder-app  | --------------------------> |   library-app   |
+---------------------+                             +-----------------+
                                                             ^
                                  GET /api/v1/samples/search |
                                                             v
+---------------------+                             +-----------------+
|   Client / Consumer | <-------------------------- | openvoices-svc  |
+---------------------+                             +-----------------+
```

### 3.2 External Technical Dependencies *(Proposal)*
* **Database Management System**: PostgreSQL 15+ for transactional catalogue and rights storage *(Proposal)*.
* **Object Storage Service**: AWS S3 or MinIO API-compatible object store for audio masters and consent documents *(Proposal)*.
* **Media Processing Utilities**: `ffmpeg` and `sox` binaries installed in execution environment for EBU R128 loudness normalisation *(Proposal)*.
* **Task Broker**: Redis or RabbitMQ for handling asynchronous task queues *(Proposal)*.
* **C2PA Tooling**: C2PA Rust/Python SDK for embedding origin and licence credentials into audio containers *(Proposal)*.

---

## 4. Risks and Mitigations

| Risk Event | Severity | Likelihood | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **PII Data Leakage to Public Catalogue** | High | Low | **Architectural Isolation**: Strict separation of database schemas. Separate database connection roles for catalogue APIs versus PII admin tasks. Automated security tests verifying PII suppression on public endpoints. |
| **Asynchronous Processing Bottlenecks** | Medium | Medium | **Decoupled Architecture**: Ingestion API acknowledges receipt with `201 Created` immediately after storage, offloading audio normalisation, ASR alignment, and embedding extraction to independent background worker pools. |
| **Public BCP 47 Code Sequence Collisions** | Low | Low | **Database Transaction Locking**: Atomically increment location and date sequence numbers (`seq`) within database transactions, falling back to permanent UUIDs (`sample_id`) as the immutable internal reference. |
| **Ingestion Payload Inconsistency** | Medium | Medium | **Strict Schema Validation**: Validate input JSON payloads against strict OpenAPI schemas at the API boundary, rejecting incomplete or malformed requests immediately with detailed validation errors. |
| **Third-Party Processing Failure (ASR / Embedding)** | Low | Medium | **Graceful Degradation**: If external verification steps fail or timeout, place the sample into a `PENDING_REVIEW` administrative queue without crashing the main ingestion pipeline. |
