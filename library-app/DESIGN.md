# Open Voices: `library-app` Design Document

## 1. Purpose

The `library-app` is the central, server-hosted web application and repository platform for the Open Voices ecosystem. It acts as the canonical source of truth for consent-verified, African-accented English voice samples, metadata indexing, consent audit trails, and rights clearance.

The application serves two primary functional roles:
1. **Ingestion & Data Management Pipeline**: Receives raw audio captures, metadata payloads, identity attestations, and signed consent artefacts from `field-recorder-app`.
2. **Catalogue & Search Backend**: Serves search queries and rights verification requests to `openvoices-service` for dialogue synthesis pipelines, while providing administrative interfaces for audio validation, identity segregation, and licence tracking.

---

## 2. Users

The `library-app` caters to four primary categories of users and downstream consumers:

* **Field Contributors & Collectors (Indirect)**: Interact with `library-app` via the `field-recorder-app` ingestion interface to submit freshly captured voice recordings and consent documentation.
* **Catalogue Administrators & Quality Auditors**: Internal staff and trusted community validators who inspect ingested samples, perform quality checks (normalisation, ASR script verification), process speaker identity verification, review anti-fraud signals, and assign public authenticity grades.
* **Service Integrations (`openvoices-service`)**: Automated service clients that query `library-app` to retrieve rights-cleared voice samples based on specific geographic, demographic, and ethnic matching criteria for text-to-speech (TTS) and voice generation pipelines.
* **Commercial Licensees & Buyers *(Proposal)***: Enterprise clients, podcasters, and game developers accessing a web user interface to browse the public catalogue, review provenance, verify C2PA Content Credentials, and purchase appropriate licensing rights.

---

## 3. Core Features

### 3.1 Ingestion & Processing Engine
* **Payload Ingestion**: Accepts multipart ingestion payloads containing 48 kHz / 24-bit WAV or FLAC audio, JSON metadata, app liveness attestations, and immutable consent documents.
* **Automated Audio Normalisation**: Process raw master recordings to ensure compliance with studio standards (normalised to EBU R128 at −23 LUFS).
* **Public Code Generation**: Assigns structured public IDs formatted according to BCP 47 and Open Voices conventions: `en-{ISO3166}-{x}-{l1slug}-{sex}-{ageband}-{locality}-{yyyymmdd}-{seq}`.
* **Internal Identifier Isolation**: Generates a permanent internal UUID (`sample_id`) for each recording. If a take is withdrawn, its public code and internal UUID are retired and never reused.

### 3.2 Identity & Consent Management
* **Strict PII Segregation**: Stores legal names, national identity documentation, and liveness verification records in an isolated, encrypted identity store. Identity data is strictly decoupled from the public catalogue.
* **Consent Audit Logging**: Links every `VoiceSample` to an immutable `ConsentArtefact` detailing approved licensing scope (commercial use, AI training, voice cloning, broadcast, advertising, attribution).

### 3.3 Anti-Fraud & Authenticity Verification
* **Speaker Embedding Verification**: Extracts voice embeddings from submitted audio to detect duplicate registrations across multiple speaker accounts.
* **Synthetic & Replay Screening**: Runs detection algorithms to screen out spoofed, replayed, or AI-generated audio takes.
* **ASR Script Alignment**: Verifies that the spoken audio matches the assigned reading script.
* **Authenticity Grading**: Combines self-declared metadata, community listener checks, and identity validation to publish a public `authenticity_grade`.

### 3.4 Catalogue Query & Metadata API
* Provides structured search endpoints filterable by country (ISO 3166), self-declared ethnic group, first language (ISO 639-3), gender, age band, and specific rights flags (`ai_training_allowed`, `commercial_use_allowed`).
* Embeds C2PA Content Credentials into exported audio files, verifying recording origin and licence terms.

---

## 4. Architecture

`library-app` is structured as a modular monolithic server application *(Proposal)* to simplify deployment and ensure tight control over data ingestion and identity storage.

```
+-----------------------------------------------------------------------------------+
|                                  library-app                                      |
|                                                                                   |
|  +------------------+     +-----------------------+     +----------------------+  |
|  | Ingestion API    |     | Catalogue Search API  |     | Admin Web Console    |  |
|  +------------------+     +-----------------------+     +----------------------+  |
|            |                          |                            |              |
|  +-----------------------------------------------------------------------------+  |
|  |                           Core Application Business Logic                   |  |
|  +-----------------------------------------------------------------------------+  |
|            |                          |                            |              |
|  +------------------+     +-----------------------+     +----------------------+  |
|  | Audio Processing |     |  Isolated PII Vault   |     | Consent & Metadata   |  |
|  | Task Queue       |     |  (Restricted Store)   |     | Database             |  |
|  +------------------+     +-----------------------+     +----------------------+  |
+------------|--------------------------|----------------------------|--------------+
             v                          v                            v
   +-------------------+      +-------------------+        +-------------------+
   | Object Storage    |      | Encrypted DB      |        | Relational DB     |
   | (Masters/Previews)|      | (Identity/PII)    |        | (Catalogue/Rights)|
   +-------------------+      +-------------------+        +-------------------+
```

### Architectural Components *(Proposal)*

1. **API Layer**: Exposes HTTP endpoints for ingestion, service queries, and administrative management. Handled via a framework such as Node.js or Python FastAPI.
2. **Asynchronous Audio Processing Queue**: Handles background jobs including EBU R128 loudness normalisation, preview file generation (with audio watermarking), ASR verification, speaker embedding extraction, and C2PA metadata embedding.
3. **Relational Metadata Store (e.g., PostgreSQL)**: Houses catalogue indexing data, rights records, public sample codes, and consent link references.
4. **Isolated Identity Store**: Encrypted database containing sensitive user identity checks, accessible only by authorised verification processes.
5. **Object Storage**: High-durability storage bucket storing master WAV/FLAC files, watermarked previews, and raw consent artefacts.

---

## 5. Data Model

The data schema implements the shared entities defined in the Open Voices Shared Interface Contract, supplemented by internal administration fields.

### 5.1 `VoiceSample` Entity

```json
{
  "sample_id": "c39a82e0-711e-4029-9e8c-8f4316d99411",
  "public_code": "en-NG-x-yoruba-f-30s-lagos-20261111-001",
  "country_iso3166": "NG",
  "ethnic_group_self": "Yoruba",
  "l1_iso639_3": "yor",
  "place_socialised": "Lagos, Nigeria",
  "gender": "female",
  "age_band": "30s",
  "authenticity_grade": "A1_VERIFIED",
  "consent_artefact_id": "7f8b91c2-3e4a-4d56-8a90-1234567890ab",
  "rights": {
    "ai_training_allowed": true,
    "commercial_use_allowed": true,
    "cloning_allowed": false,
    "broadcast_allowed": true
  },
  "royalty_share": 0.15,
  "master_file_uri": "s3://openvoices-masters/NG/c39a82e0-711e-4029-9e8c-8f4316d99411.wav",
  "created_at": "2026-11-11T10:30:00Z"
}
```

### 5.2 `ConsentArtefact` Entity *(Proposal)*

```json
{
  "consent_artefact_id": "7f8b91c2-3e4a-4d56-8a90-1234567890ab",
  "version": "v2.1",
  "language": "en",
  "signed_timestamp": "2026-11-11T10:28:15Z",
  "signature_proof_uri": "s3://openvoices-consent/signatures/7f8b91c2.pdf",
  "clauses": {
    "commercial_use": true,
    "ai_training": true,
    "voice_cloning": false,
    "attribution_required": true,
    "territory": "WORLDWIDE",
    "term": "PERPETUAL"
  }
}
```

### 5.3 `SpeakerIdentity` Entity (Restricted PII Vault) *(Proposal)*

```json
{
  "speaker_id": "a9012345-6789-0abc-def1-234567890abc",
  "sample_ids": ["c39a82e0-711e-4029-9e8c-8f4316d99411"],
  "legal_name_encrypted": "AES256:...",
  "liveness_check_status": "PASSED",
  "speaker_embedding": [-0.014, 0.082, 0.115, "..."],
  "verification_timestamp": "2026-11-11T10:25:00Z"
}
```

---

## 6. Interfaces to the Other Two Components

`library-app` interfaces directly with `field-recorder-app` for ingestion and with `openvoices-service` for sample queries.

### 6.1 Ingestion Interface (`field-recorder-app` $\rightarrow$ `library-app`)

Receives captured audio files, speaker demographic metadata, signed consent records, and app liveness attestations.

* **Endpoint**: `POST /api/v1/ingest` *(Proposal)*
* **Content-Type**: `multipart/form-data`
* **Request Payload**:
  * `audio`: File (48 kHz / 24-bit WAV or FLAC)
  * `metadata`: JSON string mapping `ethnic_group_self`, `l1_iso639_3`, `place_socialised`, `gender`, `age_band`.
  * `consent`: JSON payload or signed PDF artefact.
  * `identity`: Attested app liveness check token and device signature.
* **Response**: `201 Created`
```json
{
  "status": "INGESTED",
  "sample_id": "c39a82e0-711e-4029-9e8c-8f4316d99411",
  "public_code": "en-NG-x-yoruba-f-30s-lagos-20261111-001",
  "processing_queue_id": "job_9982341"
}
```

### 6.2 Catalogue Query Interface (`openvoices-service` $\leftrightarrow$ `library-app`)

Queries rights-cleared voice samples for automated synthesis pipelines.

* **Endpoint**: `GET /api/v1/samples/search` *(Proposal)*
* **Headers**: `Authorization: Bearer <service_token>`
* **Query Parameters**:
  * `country`: String (e.g. `NG`)
  * `ethnic_group`: String (e.g. `Yoruba`)
  * `gender`: String (e.g. `female`)
  * `age_band`: String (e.g. `30s`)
  * `ai_training_allowed`: Boolean (default: `true`)
  * `commercial_use_allowed`: Boolean (default: `true`)
* **Response**: `200 OK`
```json
{
  "count": 1,
  "samples": [
    {
      "sample_id": "c39a82e0-711e-4029-9e8c-8f4316d99411",
      "public_code": "en-NG-x-yoruba-f-30s-lagos-20261111-001",
      "country_iso3166": "NG",
      "ethnic_group_self": "Yoruba",
      "l1_iso639_3": "yor",
      "place_socialised": "Lagos, Nigeria",
      "gender": "female",
      "age_band": "30s",
      "authenticity_grade": "A1_VERIFIED",
      "consent_artefact_id": "7f8b91c2-3e4a-4d56-8a90-1234567890ab",
      "rights": {
        "ai_training_allowed": true,
        "commercial_use_allowed": true
      },
      "audio_resource_url": "https://cdn.openvoices.example/audio/c39a82e0.flac?token=..."
    }
  ]
}
```

---

## 7. Assumptions and Open Questions

### 7.1 Assumptions *(Explicitly Labeled)*
* **Assumption**: Audio normalisation and embedding extraction tasks will run asynchronously in background workers, allowing the `/api/v1/ingest` endpoint to acknowledge receipt instantly.
* **Assumption**: Direct access to raw identity PII will be restricted to system administrators with mandatory multi-factor authentication and auditing enabled.
* **Assumption**: Access to master audio assets for `openvoices-service` will be delivered via short-lived pre-signed URLs or secure internal streams.
* **Assumption**: Initial prototype implementations will operate on a single primary database cluster, deferring multi-region cross-border replication.

### 7.2 Open Questions *(Explicitly Labeled)*
* **Open Question**: How will community listener validation votes be aggregated into a formal scoring algorithm to dynamically upgrade or downgrade a sample's published `authenticity_grade`?
* **Open Question**: How should micropayment settlements processed via x402 and USDC on Base by `openvoices-service` trigger automated royalty share allocations back to speaker accounts registered in `library-app`?
* **Open Question**: What specific data retention policies apply to identity verification artefacts under local African data sovereignty regulations (e.g. NDPR in Nigeria, POPIA in South Africa)?
