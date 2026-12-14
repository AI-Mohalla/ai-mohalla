---
title: "Current limitations"
description: "Know what this preview does and what is still planned."
---

AI Mohalla is a development preview. These docs describe the current implementation, not every capability in the longer-term vision.

## Available now

- Text goals, with a 20,000-character limit and four preferences.
- Keyword-based task classification and routing over a capability registry.
- One execution per run using a mock, OpenAI-compatible or Anthropic adapter.
- Saved successful/failed runs and a trace explaining selection and execution.
- A web interface and a small HTTP API.

## Not available yet

| Area | Current limitation |
| --- | --- |
| Conversation | Every run is independent; there is no shared chat memory |
| Inputs | No file uploads, images, document fetching, or live web retrieval |
| Execution | No code execution, external tools, agents, or multi-step workflows |
| Reliability | One attempt by default. Catalog-aware API settings can permit bounded fallback after definitive failures. Tasks support idempotency keys |
| Evaluation | Task output is not automatically judged; Labs supports human assessments and limited JSON/phrase checks |
| History | Owned task history and saved Labs comparisons are available; no shared memory or semantic search |
| Identity | Email/password accounts and cookie sessions are available; no email verification/recovery, OAuth, MFA or client API keys |
| Delivery | No streaming; Labs can stop future calls, but cannot undo active provider work |
| Usage | Reported token usage is saved and shown; unknown values stay unknown. No measured monetary cost, billing or hard spending caps |
| Hosting | No managed public product endpoint is configured by this repository |

## Expectations for integrations

Use the preview for development and evaluation. Keep instances with live provider credentials controlled by their operator. Trace metadata and relative tiers should not be treated as quality guarantees or a bill.

The roadmap is maintained by the project contributors. Planned features should only be used after they become available and their contracts are documented here.
