# Open Voices Library App — Design Document

## 1. What Open Voices Is

Open Voices is a service where users buy specific ethnic audio voice samples to license authentic accents from countries and regions. The samples are **English spoken with the accent of each ethnic group**, not recordings in African languages. The differentiator is precise, authentic samples; the moat is the data.

The full catalogue model covers every ethnic group in each African country, both genders, and six age groups (child, teen, young adult, adult, middle age, old). Each category (group × gender × age group) is a **set of three English clips: short 30 s, medium 1 min and long 3 min**. Recordings are made in a mobile app with ID verification, so only approved recordings are submitted.

The **Open Voices Library App** is the standalone, server-hosted catalogue for these sample sets. This document describes the current prototype and matches the code in this folder.

### What the prototype does
* **Login:** email login that creates a session (prototype, no password).
* **Catalogue and search:** approved sample sets of ethnic-group English accents. Four filters, in this order: **ethnic group, gender, age and country**.
* **Coverage map:** a Leaflet map with one marker per country, showing the region, pilot role, ethnic groups and number of approved sets.
* **Rendering minutes:** users buy rendering minutes against a chosen voice (sample set).
* **Script rendering:** users paste an English script and render it in the selected voice's accent. The prototype renderer produces placeholder tones, not speech.
* **Agent access:** a REST API, an MCP server, and x402 purchases in USDC on Base (Sepolia testnet) for agents that want samples and licences.

### Standalone boundary
The library app is fully standalone. It does not depend on the field recorder app, the Open Voices service or the website. All records and audio live in its own SQLite database and storage folder.

### Licensing, jurisdiction and data protection
* Licences are **buyouts**: a one-off payment, with no ongoing payments to any party. The prototype licence text is placeholder wording pending business review.
* The operator is a UK business, so **UK GDPR** applies. Voiceprints (biometric data used for identification) and ethnic origin are special-category data, which shapes how consent, ID verification and provenance must be handled when real recordings arrive.

---

## 2. Architecture (Prototype)

* **Web framework and API:** FastAPI.
* **Database:** SQLite via Python's `sqlite3` module (`app/database.py`).
* **Web UI:** Jinja2 template (`app/templates/index.html`) with Leaflet.js and OpenStreetMap tiles.
* **Audio storage:** local folder (`./data/audio/`) for placeholder clip WAVs and rendered output.
* **Rendering:** pluggable `VoiceRenderer` interface with `StubWavRenderer`.
* **MCP:** built in, over HTTP (`POST /mcp`) and stdio (`python -m app.mcp_server`).

```
 +-------------------------------------------------------------------+
 |                      Open Voices Library App                      |
 |  +------------------+    +------------------+    +-------------+  |
 |  |  Jinja2 + HTML   |    |    REST API      |    |  MCP Server |  |
 |  |  Leaflet.js Map  |    |  (FastAPI /docs) |    | (HTTP/stdio)|  |
 |  +--------+---------+    +--------+---------+    +------+------+  |
 |           +-----------------------+---------------------+         |
 |                    +--------------v--------------+                |
 |                    |    FastAPI Core Services    |                |
 |                    +--------------+--------------+                |
 |         +-------------------------+-------------------------+     |
 |  +------v------+           +------v------+           +------v---+ |
 |  | SQLite DB   |           | Local Audio |           | Pluggable| |
 |  | voices,     |           | clip WAVs,  |           | Renderer | |
 |  | clips, ...  |           | renders     |           |          | |
 |  +-------------+           +-------------+           +----------+ |
 +-------------------------------------------------------------------+
```

---

## 3. Data Model

### Users and sessions
* `users`: `id`, `email`, `display_name`, `created_at`.
* `sessions`: `token`, `user_id`, `created_at`.

### Sample sets (`voices`)
Each row is one sample set, which the API calls a "voice": English spoken with one ethnic group's accent, by one gender and age group.

| Field | Meaning |
| :--- | :--- |
| `id`, `sample_id` | Public sample ID in the research format `en-{ISO3166}-x-{group slug}-{sex}-{age group}-{locality}-{yyyymmdd}-{seq}`, e.g. `en-ZM-x-bemba-f-adult-lusaka-20261229-001` |
| `spoken_language`, `spoken_language_iso639_3` | Always `English` / `eng` |
| `bcp47` | Interoperable BCP 47 tag, `en-{ISO 3166-1 alpha-2}`, e.g. `en-ZM` |
| `bcp47_private_use` | BCP 47 tag with the `x-` private-use extension for group, sex, age group and locality, e.g. `en-ZM-x-bemba-f-adult-lusaka` |
| `country`, `country_iso3166` | Country name and ISO 3166-1 alpha-2 code |
| `region` | UN region, e.g. `Southern Africa` |
| `pilot_role` | `pilot` or `control` |
| `ethnic_group` | Ethnic group name as listed in the project ethnic-groups table |
| `gender` | `female` or `male` |
| `age_group` | `child`, `teen`, `young-adult`, `adult`, `middle-age` or `old` (seed uses adult groups only). Provisional ranges: child 5–12, teen 13–17, young adult 18–24, adult 25–39, middle age 40–59, old 60+ |
| `city`, `latitude`, `longitude` | Locality used in the ID and for the map marker |
| `consent_status`, `id_verification_status`, `approval_status` | Consent, ID verification and review status |
| `provenance_json` | Provenance record (example flag, source, ethnic-group source, recording method, consent ID, consent model, jurisdiction, pilot role, review) |
| `licence_terms` | Buyout licence wording (prototype) |
| `price_per_minute_usdc`, `sample_price_usdc` | Placeholder prices |
| `is_example_data` | `1` for all seed rows |

**Listing rule:** a set is listed, previewable, purchasable and renderable only when `approval_status = 'approved'`, `consent_status = 'recorded'` and `id_verification_status = 'verified'`. Otherwise the API returns 404 and MCP tools report the set as not found or not approved.

### Catalogue presentation

* Age groups have provisional ranges, pending owner confirmation: child 5–12, teen 13–17, young adult 18–24, adult 25–39, middle age 40–59, old 60+. The API and MCP return `age_range`.
* Every speaker reads the same script, "A Map of Voices". It is stored once in `recording_scripts`, served at `GET /api/v1/recording-script` and shown once on the page.
* Voice cards show no description, script or licence text. Licence records are still issued and available through the API and MCP.
* The interface uses the Open Voices logo colours (ink `#1e1b17`, cream `#f3e9d8`, accent `#e08a5a`) and a local copy of the logo, `app/static/open-voices-logo.svg`.

### Clips (`clips`)
Each set has three rows: `clip_length` `30s`, `1min` and `3min`, with `target_duration_seconds` 30, 60 and 180. In the prototype each clip is a short placeholder tone WAV; the target length is metadata.

### Other tables
* `minute_balances`: rendering minutes per user and voice.
* `x402_payments`: recorded x402 payments.
* `licences`: `id`, `licence_type` (`sample` or `render`), `voice_id`, `holder_id`, `content_sha256`, `terms`, `payment_ref`, `metadata_json` (includes `licence_model: buyout`), `issued_at`.
* `renders`: rendered scripts with duration, minutes deducted, SHA-256 and licence.

### Schema migration
On start-up, a database created by the earlier prototype (generic example voices, no `ethnic_group` column) has its catalogue, clip, minute, licence and render tables dropped and recreated with the new schema. User accounts and sessions are kept.

A database that still stores the speaker's first language has the `first_language` and `first_language_iso639_3` columns dropped on start-up. Its sample sets, clips, minute balances, licences and renders are kept.

### Example seed data
24 example sets (`is_example_data: true`) for the pilot countries, using real ethnic groups from the project ethnic-groups table. 22 are approved and listed; one is `pending_review` and one is `rejected`, to exercise the listing rule. Adult age groups only.

| Country | Role | Ethnic groups |
| :--- | :--- | :--- |
| Zambia | Pilot | Bemba; Tonga, Zambezi; Lozi |
| Zimbabwe | Pilot | Shona-Zezuru; Ndebele, Tabele |
| Botswana | Pilot | Tswana-Ngwato; Kalanga |
| Namibia | Pilot | Kwanyama, Oshiwambo; Herero; Nama, Khoekhoe |
| Kenya | Control | Kikuyu; Luo |

---

## 4. Features

### Search
`GET /api/v1/voices` accepts four filters, in this order: `ethnic_group`, `gender`, `age_group` and `country` (name or ISO 3166-1 alpha-2). The web UI has the same filters in the same order, and the MCP `search_voices` tool takes the same arguments. There is no keyword or free-text search. Other filter parameters are rejected (HTTP 422 from the REST API, a tool error from MCP).

### Coverage map
`GET /api/v1/regions` returns one entry per country with approved sets: country, ISO code, region, pilot role, coordinates, ethnic groups, set count and set IDs. The map draws one marker per country.

### Rendering minutes
`POST /api/v1/voices/{voice_id}/minutes/purchase` adds minutes for one voice, through the prototype stub checkout or x402. `GET /api/v1/minutes` lists the user's balances.

### Script rendering
`POST /api/v1/renders` renders the pasted script with the chosen voice. Rendering is meant to produce **English speech in the selected voice's ethnic-group accent**; the response reports `rendered_language: "en"` and an `accent` such as `Bemba English (Zambia)`. `StubWavRenderer` estimates duration at about 150 words per minute (2 to 120 seconds) and writes a placeholder tone of up to 12 seconds. Minutes are deducted from the balance for that voice and a render licence is issued.

### Licensing
Sample purchases and renders issue licence records with the buyout terms and the SHA-256 of the audio.

---

## 5. Agent Access: REST API, MCP and x402

### REST API
OpenAPI documentation is at `/docs`.

| Area | Endpoints |
| :--- | :--- |
| System | `GET /health` |
| Auth | `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` |
| Catalogue | `GET /api/v1/voices`, `GET /api/v1/voices/{voice_id}`, `GET /api/v1/voices/{voice_id}/preview`, `GET /api/v1/voices/{voice_id}/clips/{clip_length}/preview`, `GET /api/v1/regions`, `GET /api/v1/recording-script` |
| Minutes | `GET /api/v1/minutes`, `POST /api/v1/voices/{voice_id}/minutes/purchase` |
| Renders | `POST /api/v1/renders`, `GET /api/v1/renders`, `GET /api/v1/renders/{render_id}/audio` |
| Samples | `POST /api/v1/voices/{voice_id}/sample/purchase`, `GET /api/v1/voices/{voice_id}/sample` |
| Licences | `GET /api/v1/licences`, `GET /api/v1/licences/{licence_id}` |
| x402 | `GET /api/v1/x402/config` |

### MCP server
1. `search_voices`: search approved sets by ethnic group, gender, age and country.
2. `list_regions`: coverage by country and region.
3. `get_voice_sample`: inspect an approved set, its three clips, hashes, buyout terms and x402 requirements.
4. `purchase_voice_licence`: buy a buyout licence for an approved set with an x402 payment header.
5. `verify_licence`: look up an issued licence.

### x402 USDC on Base Sepolia
The web UI has no x402 demo control. Agents still buy samples and buyout licences through the REST API or the MCP server using x402.

* `X402_NETWORK`: `eip155:84532` (Base Sepolia testnet)
* `X402_SAMPLE_PRICE_USDC`: `0.50`; `X402_MINUTE_PRICE_USDC`: `0.25` (placeholder prices)
* `X402_VERIFY_MODE`: `prototype` (default) or `facilitator`

Requests without payment get `402 Payment Required`. In `prototype` mode the server checks payload fields and records a simulated payment. No real funds move.

---

## 6. What Is Stubbed

| Area | Status |
| :--- | :--- |
| Login | Email only, no password or verification |
| Catalogue | 24 example sets with placeholder audio; no real recordings |
| Clip audio | Placeholder tones; target lengths (30 s, 1 min, 3 min) stored as metadata |
| Rendering | `StubWavRenderer` tones standing in for English speech in the selected accent |
| Consent, ID verification, approval | Status fields on seed data; no capture or review workflow in this app |
| Payments | Base Sepolia testnet, simulated verification by default; stub checkout for web minute purchases |
| Prices and licence wording | Placeholders |

---

## 7. Pilot Scope

* **Pilot countries:** Zambia, Zimbabwe, Botswana and Namibia, none of which has a mainstream English speech voice today.
* **Control country:** Kenya, already covered by existing English voices and corpora, as a baseline.
* **Participants:** volunteers, cohorts of 10 to 20 adults per country, split 50/50 between women and men, across the adult age groups. No minors at this stage.
* The prototype seed data follows this scope: pilot countries plus Kenya, adult age groups only.

## 8. Regional Roadmap

Coverage expands region by region: **Africa, South America, Australia, Asia, Europe**. The data model (ethnic or community group, gender, age group, country, BCP 47 tag) is intended to carry over, with community-appropriate consent and governance in each region.

---

## 9. Roadmap

### Dialogues (multi-speaker rendering) — future roadmap feature
Multi-speaker dialogue rendering is **not** part of the current prototype. It would let a script assign lines to several ethnic-group English accent voices and account for minutes per voice.

### Other next steps
1. **Real English accent rendering:** replace `StubWavRenderer` with an engine that produces English speech in the selected accent, trained or conditioned only on consented, approved sets whose buyout covers this use.
2. **Real recordings:** load approved sets from the mobile field recorder app, with real 30 s, 1 min and 3 min clips, consent records, ID verification and review.
3. **Full coverage:** extend from the pilot to every ethnic group in each African country, both genders and all six age groups, then the regional roadmap.
4. **Production payments:** move x402 from Base Sepolia testnet to Base mainnet with facilitator verification and settlement.
5. **Production login:** replace email-only login with verified login.

---

## 10. Open Questions for the Owner

1. Which engine should produce real English speech in each ethnic-group accent?
2. What production login is preferred?
3. What are the final prices for sample sets and rendering minutes, and which wallet receives payment?
4. What is the final buyout licence wording?
5. Should human web buyers pay only with USDC via x402, or also by card?
