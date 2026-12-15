---
title: "Get started"
description: "Sign in, open Chat Mode, and submit a goal."
---

Open the application URL supplied by your instance operator. On a local installation, the default is `http://localhost:3000`. For self-hosted development, follow the repository README to start the API and web app. The documentation site runs independently.

1. Choose **Sign up** or **Sign in**. Use an email address and a password of 12–128 characters. Signup signs you in immediately.
2. Open **Chat** in the workspace, or use the composer on the homepage to bring a draft into Chat.
3. Enter a text goal and choose a [priority](/using/preferences/). Try “Summarize these meeting notes in five bullets, then list decisions and open questions” followed by the notes.
4. Send the message. When the response finishes, expand its [execution trace](/using/results-and-traces/) to inspect the route and result.
5. Continue in the conversation, or start a new chat for an unrelated task.

The standard local setup uses mock inference and sandbox checkout. If your instance supports live inference, [Settings](/using/providers-and-billing/) shows connected providers and server status. To try Labs on a local instance, start the dedicated Labs worker from the repository setup instructions.
