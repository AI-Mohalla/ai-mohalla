---
title: "Providers, usage, and billing"
description: "Connect an inference provider and understand Mohalla credits and checkout."
---

## Connect a provider

Open **Settings → Connected AI Providers**. Choose OpenAI, Anthropic, Google Gemini, or Groq, enter your provider key, and save. If the instance uses a custom OpenAI-compatible endpoint, confirm the base URL before connecting an OpenAI key. A blank override can use the server's configured base URL. Use **Validate Inference** to test the connection. Validation sends a live inference request and may incur provider usage. The saved key is shown as a masked hint.

Gemini validation uses Gemini 3.5 Flash-Lite by default. Chat can route to Gemini 3.5 Flash-Lite or Gemini 3.8 Flash using your enabled connection.

Groq connects directly to GroqCloud. The built-in Groq models are GPT-OSS 20B and GPT-OSS 120B for text. Chat can route to them automatically, and Developer Mode lets you choose them for AI Agent nodes. Labs candidates are configured by the instance operator.

Chat and Developer Mode can use enabled account connections even when the server defaults to mock inference. Check the source badge and execution details to see whether a request used an account key, a server adapter, Ollama, or mock inference. Removing a saved configuration can make the server adapter available again. Keep keys in Settings and out of prompts, reports, and workflow input fields.

## Use Ollama

Start Ollama and make at least one model available on its host. In **Settings**, use **Discover Models**, select the models you want available, and save the enabled configuration. You can enter a model ID manually. Ollama must be reachable **from the API server**. The default loopback address works when the API and Ollama run on the same host. A hosted API's loopback points to the hosted server.

## Usage and billing

Open **Usage & Billing** to view your plan, available credits, usage, transactions, and payment records. Chat and workflow executions can reserve estimated credits, then settle the charged amount when execution completes. A plan can restrict available models, workflow size, runs, and concurrency.

Plan credits refresh on a 30-day cycle. Purchased credits are tracked separately. Cancelling a paid plan schedules a downgrade at the end of the current period. Available plans and packs are shown by your instance.

Sandbox checkout simulates payment. Live checkout uses Razorpay when the operator enables it. Mohalla credits and any charges invoiced directly by a connected inference provider are separate. Review both dashboards when using your own provider key.
