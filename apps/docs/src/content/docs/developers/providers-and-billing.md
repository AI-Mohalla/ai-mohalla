---
title: "Provider configuration and billing API"
description: "Read the effective inference sources, preview credits, and reconcile checkout."
---

Provider settings and billing records require a signed-in account. Use the [API quickstart](/developers/quickstart/) to obtain a session cookie.

## Provider configuration

| Request | Behavior |
| --- | --- |
| `GET /v1/runtime/status` | Reads server inference and payment modes and adapter configuration flags. |
| `GET /v1/providers/configs` | Lists connection status and effective sources. A saved key is represented by a masked hint. |
| `PUT /v1/providers/configs/{provider_key}` | Saves or updates an account connection. Supported keys are `openai_compatible`, `anthropic`, `gemini`, `groq`, and `ollama`. Include `base_url` only when needed and use `is_enabled` to control the connection. |
| `POST /v1/providers/configs/{provider_key}/validate` | Runs a real inference probe with stored or submitted settings. Inspect the validation status returned in the body. |
| `GET /v1/providers/ollama/models` | Lists models from an Ollama server reachable by the API, using its configured URL or the optional `base_url` query parameter. |
| `DELETE /v1/providers/configs/{provider_key}` | Removes the saved account configuration. |

Use authenticated `GET /v1/models` after an update to refresh model and source metadata. Keep credential request bodies out of client logs and telemetry. See [connecting providers](/using/providers-and-billing/) for the workspace flow.

For `groq`, leave `base_url` blank on save and validation. Validation defaults to `openai/gpt-oss-20b`. The connection accepts custom GroqCloud text model IDs through `custom_models`.

## Credits and checkout

Use `GET /v1/plans` for the public plan catalog and `GET /v1/usage/summary` for the account's balance and recent usage. `GET /v1/billing/dashboard` also includes packs and payment records. To preview Chat work, POST `{"content":"Summarize the supplied notes.","preference":"balanced"}` to `/v1/billing/estimate/chat`. Use workflow validation for a graph estimate.

Checkout starts at `POST /v1/billing/checkout/pack` with `pack_id` or `POST /v1/billing/checkout/subscription` with `plan_id`. Use the returned gateway mode and identifiers for the applicable checkout. Confirm completion through `POST /v1/billing/payments/verify` with the payment and gateway fields listed in the [reference](/developers/reference/). Reconcile the saved payment and balance through the billing dashboard after an ambiguous result.

`POST /v1/billing/webhooks/razorpay` receives gateway callbacks and verifies their signature server-side. Keep gateway signing credentials on the API server. `POST /v1/billing/subscription/cancel` with `{}` schedules the account's eligible paid subscription for cancellation at the end of its period.
