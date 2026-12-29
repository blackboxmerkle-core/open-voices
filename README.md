# open-voices

**Open Voices** is a catalogue of consent-verified African voice samples. This repository holds two folders: the library app and the website.

```
.
├── LICENSE        # Apache-2.0
├── README.md
├── library-app/   # Standalone, server-hosted library app
└── website/       # Open Voices landing page
```

## library-app

[`library-app/`](library-app/) is the core of Open Voices. It is a fully standalone, server-hosted application, currently a working prototype.

- Users log in, search voices by language and see the regions covered on a map.
- Users buy rendering minutes for a chosen voice, then paste a script and have it rendered.
- Agents that want voice samples and licences use the REST API, the MCP server and an x402 purchase facility paid in USDC on Base.
- Multi-speaker dialogues are on the roadmap.

See the [library-app README](library-app/README.md) to run it, [DESIGN.md](library-app/DESIGN.md) for the design and [EXECUTION_PLAN.md](library-app/EXECUTION_PLAN.md) for the plan.

## website

[`website/`](website/) is the Open Voices landing page. It is a static site with no build step, set up for Firebase Hosting.

See the [website README](website/README.md) to preview and deploy it.

## Licence

This repository is licensed under the [Apache License 2.0](LICENSE).
