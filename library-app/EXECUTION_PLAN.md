# Open Voices Library App — Execution Plan

## Sequencing

The library app is the core of Open Voices and is built first. The commercial components will be built later, once the library is live and the owner is happy with it.

## 1. Product Scope

Open Voices sells specific ethnic audio voice samples that license authentic accents from countries and regions. Every sample is **English spoken with the accent of an ethnic group**. The catalogue model is every ethnic group in each African country, both genders and six age groups (child, teen, young adult, adult, middle age, old), each as a set of three English clips (30 s, 1 min, 3 min). Licences are buyouts. The jurisdiction is the UK.

The library app must stay standalone and provide: login; filters for ethnic group, gender, age and country; a map of regions covered; buying rendering minutes against a voice; pasting a script and rendering it; and an MCP server, REST API and x402 USDC on Base purchase facility for agents that want samples and licences.

## 2. Phase 1 — Standalone Prototype (Completed, realigned to the spec)

### Delivered
* FastAPI server, SQLite database, Jinja2 UI with a Leaflet map.
* Email login with session cookie and Bearer token.
* Data model for ethnic-group English accent sets: ethnic group, gender, age group, country (ISO 3166), BCP 47 tag and sample ID, three clips per set (30 s, 1 min, 3 min), consent, ID verification and approval status, and provenance.
* Only approved, consented and ID-verified sets are listed or sold.
* Filters for ethnic group, gender, age and country, in that order, in the UI, REST API and MCP.
* Coverage map by country and region.
* Rendering minutes per voice, and script rendering reported as English in the selected accent (placeholder audio).
* Buyout licence records for sample purchases and renders.
* REST API (`/docs`), MCP server (HTTP and stdio), x402 USDC on Base Sepolia testnet. The web UI does not include an x402 demo; x402 sample purchases are for agents through the API and MCP.
* 24 example sets for Zambia, Zimbabwe, Botswana, Namibia and Kenya (control), adult age groups only.
* Provisional age ranges (child 5–12, teen 13–17, young adult 18–24, adult 25–39, middle age 40–59, old 60+), one shared recording script, simplified voice cards and the Open Voices logo colour scheme.

### Acceptance criteria
- [x] `uvicorn app.main:app` starts and creates the database and example sets.
- [x] The catalogue lists only approved sets of English ethnic-group accents.
- [x] Filters by ethnic group, gender, age and country work in the API and MCP.
- [x] The map shows coverage by country.
- [x] Minutes can be bought per voice and scripts rendered, with a licence issued.
- [x] x402 sample purchase and MCP tools work on approved sets and refuse unapproved ones.
- [x] All `pytest` tests pass.

## 3. Pilot

* Countries: Zambia, Zimbabwe, Botswana and Namibia, with Kenya as control.
* Volunteers, cohorts of 10 to 20 adults per country, split 50/50 between women and men. No minors at this stage.
* Next library work for the pilot: import approved recordings (real 30 s, 1 min and 3 min clips) with their consent, ID verification, approval and provenance records, replacing the example sets.

## 4. Phase 2 — Real Audio and Rendering

* Replace placeholder clip audio with real approved recordings.
* Replace `StubWavRenderer` with an engine that renders English speech in the selected ethnic-group accent, using only sets whose buyout covers rendering.
* Move audio storage from local disk to object storage.
* Run longer renders as background jobs.

## 5. Phase 3 — Production Payments, Login and Licensing

* Move x402 from Base Sepolia testnet to Base mainnet with facilitator verification and settlement.
* Replace email-only login with verified login, and add API keys for agents.
* Finalise the buyout licence wording and issue licence documents with each purchase and render.
* UK GDPR handling for special-category data (voiceprints and ethnic origin) in stored records.

## 6. Phase 4 — Coverage Growth and Dialogues

* Extend coverage from the pilot to every ethnic group in each African country, both genders and all six age groups.
* Regional roadmap after Africa: South America, Australia, Asia, Europe.
* **Dialogues (roadmap):** multi-speaker rendering that assigns lines to several ethnic-group English accent voices, with minutes accounted per voice. Not built.

## 7. Verification

```bash
cd library-app
pytest -v
```

The tests cover health and the home page, the English ethnic-accent catalogue, search and filters, the approved-only rule, map coverage, clip previews, login, minutes and rendering, x402 purchases, the MCP tools and removal of the old first-language columns.
