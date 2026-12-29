# open-voices

**Open Voices** is a service where users buy specific ethnic audio voice samples to license authentic accents from countries and regions. The samples are **English spoken with the accent of each ethnic group**, and the differentiator is precise, authentic samples. This repository holds two folders: the library app and the website.

```
.
├── LICENSE        # Apache-2.0
├── README.md
├── library-app/   # Standalone, server-hosted library app
└── website/       # Open Voices landing page
```

## library-app

[`library-app/`](library-app/) is the core of Open Voices. It is a fully standalone, server-hosted application, currently a working prototype.

- The catalogue holds sets of English clips (30 s, 1 min, 3 min) spoken with the accent of a specific ethnic group, tagged by country, ethnic group, speaker's first language, gender and age group. Only approved, consented and ID-verified sets are listed or sold.
- Users log in, search by the speaker's first language, filter by country, ethnic group, gender and age group, and see coverage by country and region on a map.
- Users buy rendering minutes against a chosen voice, then paste an English script and have it rendered in that voice's accent.
- Agents that want samples and buyout licences use the REST API, the MCP server and an x402 purchase facility paid in USDC on Base.
- The prototype's example data covers the pilot countries Zambia, Zimbabwe, Botswana and Namibia, with Kenya as the control.
- Multi-speaker dialogues are on the roadmap.

See the [library-app README](library-app/README.md) to run it, [DESIGN.md](library-app/DESIGN.md) for the design and [EXECUTION_PLAN.md](library-app/EXECUTION_PLAN.md) for the plan.

## website

[`website/`](website/) is the Open Voices landing page. It is a static site with no build step, set up for Firebase Hosting.

See the [website README](website/README.md) to preview and deploy it.

## Licence

This repository is licensed under the [Apache License 2.0](LICENSE).
