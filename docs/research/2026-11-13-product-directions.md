---
id: RESEARCH-2026-11-13-mohalla-product-directions
created: 2026-11-13
topic: Differentiated product directions for AI Mohalla
mode: standard
sources:
  - https://openrouter.ai/docs/guides/routing/routers/auto-router
  - https://vercel.com/docs/ai-gateway/models-and-providers/provider-options
  - https://docs.litellm.ai/docs/proxy/users
  - https://help.poe.com/hc/en-us/articles/19945140063636-Poe-Purchases-FAQs
  - https://custom.typingmind.com/features/manage-chat-models
  - https://help.openai.com/en/articles/10169521-projects-in-chatgpt
  - https://support.claude.com/en/articles/9517075-what-are-projects
  - https://support.google.com/gemini/answer/13695044?hl=en
  - https://www.perplexity.ai/en-GB/hub/products/projects
  - https://www.perplexity.ai/changelog/teammates-fully-local-computer-on-mac-and-voice-mode
  - https://support.google.com/gemininotebook/answer/16179559?hl=en
  - https://langfuse.com/docs/observability/features/sessions
  - https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues
  - https://www.inngest.com/docs/durable-execution/best-practices
  - https://docs.n8n.io/build/integrate-ai/ai-examples/human-in-the-loop-for-tools.md
  - https://help.getguru.com/docs/verifying-and-unverifying-cards
  - https://help.filestage.io/en/articles/9113215-how-to-verify-that-everyone-s-feedback-has-been-met
  - https://respond.io/help/ai-skills/using-ai-skills
  - https://www.intercom.com/help/en/articles/14468561-human-in-the-loop-approvals-for-fin-procedures
  - https://presidio.dataprivacystack.org/
  - https://www.bemyeyes.com/bme-ai/
  - https://www.oecd.org/en/publications/generative-ai-and-the-sme-workforce_2d08b99d-en.html
  - https://survey.stackoverflow.co/2026/knowledge
  - https://www.microsoft.com/en-us/research/publication/the-impact-of-generative-ai-on-critical-thinking-self-reported-reductions-in-cognitive-effort-and-confidence-effects-from-a-survey-of-knowledge-workers/
  - https://cmrindia.com/2025/06/24/67-of-msmes-demonstrate-digital-readiness-across-core-and-advanced-technologies-finds-cmr-study/
  - https://indiasmeforum.org/digishaastra/assets/docs/Final-META-Report-Card-2025.pdf
  - https://respond.io/help/ai-agents/ai-agents-known-limitations-and-workarounds
status: Research hypotheses; not an approved product or implementation plan
tags: [product-strategy, validation, competition, ai-systems]
---

# AI Mohalla: find a recurring job before building the platform

## Diagnosis and executive summary

**My assessment: the original concept is insufficiently differentiated as a standalone commercial product.** OpenRouter documents automatic model selection with allow/exclude lists and cost preferences; Vercel documents provider restrictions and failover; Poe explicitly sells consolidated access through one subscription.[1][2][4] This does not prove that every customer is satisfied. It means those capabilities alone give a customer little reason to adopt an unknown supplier.

**The more promising opportunity is a narrow operational job whose completion somebody must own.** My recommendation is to validate **voice-note order amendments for one local business segment** first, provided the team can recruit real operators. Keep **an exception desk for automation agencies** as the developer-first alternative, and **approved business-fact change propagation** as the third experiment. These are hypotheses, not discovered market gaps.

Four conclusions guide the recommendation:

- **Do not make replacing a customer's assistant a prerequisite.** ChatGPT and Claude already organize ongoing work; Gemini connects to other applications; Perplexity advertises shared files and persistent project context.[6][7][8][9] Mohalla can instead attach to an existing workflow.
- **Broad adoption evidence is not evidence of demand for another AI subscription.** OECD findings cover perceived SME benefits and adoption barriers; they do not validate any Mohalla concept.[22] Require repeat use on real work and a paid continuation.
- **The incumbent benchmark must include ordinary software.** Guru documents ownership and content verification, Filestage records review decisions, and Inngest supports durable execution.[16][17][14] AI does not make those jobs unoccupied markets.
- **Treat routing research and product discovery as separate decisions.** A controlled study of routing trade-offs could be a worthwhile major-project contribution. Commercial success would additionally require a buyer, distribution, and a demonstrated advantage in a recurring job. This is strategic analysis, not a claim that the prototype already has either.

## Scope, assumptions, and evidence rules

Research date: **13 November 2026**. Standard, single-agent research, with three search/read/refinement rounds. The assumed team is small, has no proprietary distribution or training data, and can potentially reach Indian developers, agencies, and local businesses. Those access assumptions must be tested; they are not facts about the team.

The four questions were: what incumbents cover; what user problems have evidence; which materially different products could address them; and which experiments can reject weak directions quickly.

**Evidence notation:** **D** means documented capability, not independently tested performance. **V** means a vendor's product or benefit claim. **E** means empirical evidence with stated limitations. **H** means a proposed need, experience, or commercial hypothesis. Unmarked recommendations and comparisons are my analysis. Numbered citations refer to linked sources below.

The competitive map is representative, not exhaustive. Absence from this report is never evidence of novelty. Plan, region, rollout, and integration constraints can change availability. No competitor accounts were purchased or benchmarked.

### Prototype reality

Local code inspection confirms that `Orchestrator.run()` selects one capability, calls one adapter, accepts the result through a pass-through evaluator, and persists the run. The adapter factory recognizes mock and OpenAI-compatible implementations. See [pipeline](../../apps/api/app/orchestration/pipeline.py), [evaluator](../../apps/api/app/orchestration/evaluate.py), and [factory](../../apps/api/app/providers/factory.py). The [project context](../project-context.md) and [roadmap](../roadmap.md) distinguish implemented foundations from future billing, recovery, and evaluation work.

Reuse the authentication, adapter boundary, and persistence experience where useful. Do not let sunk implementation effort determine the product. This report proposes no change to the [product source of truth](../../AI_Mohalla_Application_Context.md).

## Competitive landscape

| Category / product | Documented capability or vendor claim | Implication for Mohalla; important unknown |
|---|---|---|
| Gateway: OpenRouter | **D:** automatic selection, model restrictions, cost-tier preferences and account defaults.[1] | Automatic selection plus control is occupied. Its quality on a particular customer's work remains untested here. |
| Gateway: Vercel AI Gateway | **D:** provider ordering, hard allowlists, failover and cost/latency sorting.[2] | A unified integration with provider restrictions is not enough. Implementation semantics matter more than a feature checklist. |
| Gateway: LiteLLM | **D:** personal, team and agent budgets; database-backed enforcement with documented deployment caveats.[3] | Budget controls are established infrastructure. A UI toggle is not proof of a hard spending guarantee. |
| Aggregator: Poe | **D:** one subscription, compute points and access to multiple bots/modalities.[4] | Direct overlap with subscription consolidation. Effective value depends on the user's actual workload and limits. |
| Aggregator: TypingMind Teams | **V:** multiple model families in one managed team workspace.[5] | A shared multi-model interface is also occupied. Privacy and savings claims were not independently audited. |
| Assistant: ChatGPT | **D:** projects organize chats, files and instructions, with sharing subject to availability/settings.[6] | Generic continuity and shared context face an incumbent alternative. |
| Assistant: Claude | **D:** project knowledge and histories; a newer project experience is in a staged beta rollout.[7] | Do not compare Mohalla against a stateless chat box or assume beta availability for every user. |
| Assistant: Gemini | **D:** connected applications can supply context and perform supported actions; availability varies.[8] | “Take the answer into another app” alone is a weak differentiator. |
| Assistant/workflow: Perplexity | **V:** Projects combine persistent files, memory and connectors; its November changelog also describes local execution on supported Macs and ongoing agents.[9][10] | Generic shared memory, monitoring, or local AI are not empty categories. Hardware and plan requirements limit the comparison. |
| Source-grounded work: Gemini Notebook / NotebookLM URL | **D:** source-linked citations; the current help page also describes experimental artifact/action features.[11] | Attaching citations is not a unique product and does not establish truth. |
| Developer operations: Langfuse | **D:** session replay/grouped traces and expert annotation queues, including corrected outputs.[12][13] | Logging, replay views, and human evaluation queues already exist. |
| Execution: Inngest | **D:** durable steps and explicit guidance for external-side-effect idempotency.[14] | Mohalla should integrate existing execution infrastructure rather than invent a runtime. |
| Workflow: n8n | **D:** pause tool execution for approval or denial through multiple channels.[15] | Human approval alone is a feature, not an opportunity. |
| Knowledge: Guru | **D:** content owners, verification states, review intervals and automated verification options.[16] | “Keep the knowledge base fresh” needs a much narrower buyer/job. |
| Collaboration: Filestage | **D:** version comparison, review history, and exportable review reports.[17] | A generic approval ledger would enter an established category. |
| Messaging operations: respond.io | **D:** transcribed incoming audio can drive contact updates and assignment; message-format limits apply.[18][27] | A generic multilingual WhatsApp AI assistant is not a sufficient proposition. |
| Support workflow: Intercom Fin | **D:** human review can pause a procedure, collect a decision, resume, or hand over the conversation.[19] | Avoid rebuilding a generic support escalation desk. |
| Data preparation: Presidio | **D:** configurable detection/anonymization; documentation explicitly disclaims finding all sensitive information.[20] | Privacy preparation is possible infrastructure, not a blanket privacy guarantee. |
| Accessibility: Be My AI | **V:** free visual AI assistance with human support available for harder requests.[21] | A general accessibility assistant faces a capable free alternative. |

**Commercial inference:** provider breadth is useful procurement flexibility. It is not yet Mohalla's reason to exist. Open-weight support may matter for a particular deployment, but the team should require a real customer constraint before paying its operational cost.

## What the evidence supports—and what it does not

### Stronger evidence about broad problems

**Context and attribution matter to developers.** The 2026 Stack Overflow survey reports that 93% of respondents to its attribution question considered sourcing at least somewhat important; project goals and code/docs were prominent context needs.[23] This supports investigating context ownership and evidence trails. It does not establish willingness to buy them from Mohalla, nor represent all developers or nontechnical businesses.

**Using AI includes supervisory work.** Lee and colleagues' CHI study surveyed 319 knowledge workers and describes verification, integration, and task stewardship in their reported AI use.[24] It is self-reported evidence, not a causal demonstration that a verification product saves time. Taken with the developer survey, it supports investigating the work around generation, with limited cross-population generalization.[23][24]

**Business fit and skills can matter more than model access.** OECD's representative survey covered over 5,000 SMEs in seven countries, including Japan and Korea, and its summary reports both perceived performance gains and barriers to adoption.[22] CMR's Indian survey release also describes perceived-value, skills, and security barriers, but supplies less methodological detail and prominently discusses a commercial advisory programme.[25] Treat the latter as directional evidence, not an Indian market-size estimate.

**Execution ambiguity is a real engineering condition.** Inngest explains that a request may succeed externally before its result is recorded, so retrying can repeat the action.[14] This establishes a failure mode. It does not establish how often target agencies encounter it or whether existing tooling is inadequate.

### Concrete situations to investigate

The situations below are **H**, informed by the evidence above. Their frequency, current workaround, and financial burden have not been measured. Ask for recent artifacts before accepting an interview account.

| Person and recurring trigger | Likely current workaround and burden to measure | Proposed residual gap; evidence status |
|---|---|---|
| Small wholesaler receives several voice-note changes to one order | Re-listen, phone back, rewrite ledger; measure handling minutes, correction calls and dispatch mistakes | Preserving amendments and obtaining explicit confirmation across local SKU names; exact need unverified, messaging capability already supplied by respond.io.[18] |
| Automation agency sees a failed run after a CRM write may have succeeded | Inspect several logs, query destination, ask client; measure engineer minutes and unresolved jobs | Customer-facing resolution across tools, rather than another trace viewer; failure mechanism documented, demand unverified.[14][12] |
| Coaching centre changes a fee or timetable used in several places | Edit documents and messages separately; measure stale references and staff checking time | Track where a specific approved fact must be updated; Guru is a serious substitute.[16] |
| Freelancer receives contradictory feedback from two client stakeholders | Search email/chat, send another recap; measure clarification rounds and unpaid revisions | Explicit resolution of conflicting instructions; approval history already exists in Filestage.[17] |
| Consultant wants AI assistance on client material | Manually remove names and context; measure preparation time and lost usefulness | Reviewable, narrowly scoped data preparation in an existing assistant workflow; automated detection has known limits.[20] |
| Community helper hands an unresolved application to another volunteer | Forward a long chat, ask the person to repeat details; measure repeated intake and missing attachments | A portable case packet with consent and unresolved steps; this particular demand is speculative. |

No source establishes the willingness to pay for any of these six situations. Product documentation is evidence of competition, not independent proof of unmet need.

## Twelve substantially different directions

All experiences, advantages, costs and experiments in this section are **proposals**. “Advantage” means something Mohalla could earn, not a moat it currently possesses. Cross-provider access refers to model providers; access to business applications is a separate integration question.

### 1. Voice-note order amendments — shortlist, first test

**User/job:** a small wholesaler's order clerk must turn successive spoken changes into one confirmed order. **Experience:** “Twenty blue boxes—actually twelve, deliver Friday” produces an amendment view, unresolved SKU questions, and a read-back confirmation in the customer's language. Quantities remain unconfirmed until a person checks them.

**Adoption/payment:** the proprietor pays if dispatch corrections and staff handling time fall. The clerk keeps the existing messaging channel. **Alternatives:** phone calls, a shared sheet, and respond.io's audio/action workflow.[18] **Earnable advantage:** one trade's SKU aliases, unit conventions, amendment history, and onboarding through local distributors.

**Cross-provider:** helpful for language or availability testing, not essential. **Smallest useful prototype:** forwarded recordings, one catalogue, an editable order card and CSV export. **Dependencies/costs:** speech recognition, audio retention controls, SKU matching, human confirmation; reviewer labour and onboarding may dominate inference. Defer native messaging integration.

**Strongest failure:** a voice call or existing tool is faster once corrections are counted. **Cheap falsifier:** manually process real orders for five firms; reject the idea if none repeatedly submits orders without reminders or pays for continuation.

### 2. Exception desk for automation agencies — shortlist

**User/job:** an agency maintaining client automations must resolve jobs stuck between an AI response and a business-system action. **Experience:** “CRM update may have succeeded; customer email not sent.” The operator sees destination evidence, identifies the owner, and chooses a safe next step; unknown stays unknown.

**Adoption/payment:** the agency pays to reduce investigation time and client support work. **Alternatives:** runtime dashboards, Langfuse sessions, Inngest, n8n approvals, and support systems such as Fin.[12][14][15][19] **Earnable advantage:** reusable resolution procedures for one integration pair and a client-readable incident history across accounts.

**Cross-provider:** irrelevant to the initial job. **Prototype:** import logs from one workflow engine, associate business job IDs, and present a read-only resolution checklist. **Dependencies/costs:** reliable correlation, destination queries, credentials, retention, and later permissioned recovery; connector maintenance and support dominate. Do not claim exactly-once effects for arbitrary external APIs.

**Strongest failure:** native runtime tooling already resolves the problem, or incidents are too rare. **Cheap falsifier:** request ten recent incidents from each of three agencies; stop if they cannot show repeated costly investigation or the desk adds no time saving.

### 3. Approved business-fact change propagation — shortlist

**User/job:** an operations manager must update a fee, timetable, service area, or policy across materials used by staff and AI. **Experience:** changing an approved course fee shows three dependent brochures/reply templates, their owners, and which copies have been updated. A proposed change never silently becomes an approved fact.

**Adoption/payment:** an organisation pays to reduce contradictory information and repeated checking. Users can continue using their existing assistant; the prototype exports a small current fact sheet. **Alternatives:** Guru verification, a spreadsheet register, assistant projects and shared documents.[16][6][7] **Earnable advantage:** a narrow organisation type's fact schema and explicit change-to-destination mapping.

**Cross-provider:** irrelevant initially. **Prototype:** 20–50 facts, source link, effective date, owner, change history, and manually registered dependent documents. **Dependencies/costs:** versioning, permissions, document links, reminders and later change detection; maintenance labour is the principal risk. Use deterministic comparisons before semantic matching.

**Strongest failure:** maintaining the dependency map costs more than the errors avoided. **Cheap falsifier:** run a manual register through two real update cycles; stop if staff will not maintain ownership or use the changed export.

### 4. Client decision receipts

**User/job:** a small agency must settle contradictory stakeholder instructions before doing more work. **Experience:** two comments conflict; each stakeholder sees the exact decision needed, and the accepted choice is attached to the next deliverable.

**Adoption/payment:** fewer unpaid revisions; add an approval link to existing communication. **Alternatives:** email, shared documents, Filestage's version and review history.[17] **Earnable advantage:** contract-independent decision vocabulary for one creative service and lightweight client participation. No claim of legal enforceability.

**Cross-provider:** irrelevant. **Prototype:** paste instructions, identify conflicts manually, request a named decision, export a receipt. **Dependencies/costs:** version identity, permissions, notifications; modest hosting, potentially substantial customer onboarding.

**Strongest failure:** clients refuse another approval step or Filestage already suffices. **Cheap falsifier:** ten live deliverables using a manually assembled decision card; reject if clients ignore it or revision rounds do not decrease. This is commitment resolution, not model-output acceptance testing.

### 5. Local preparation of client material for AI

**User/job:** a consultant wants to use an existing assistant with only the necessary portions of client data. **Experience:** select a document, preview removed identifiers and sections, then copy the approved excerpt; substitutions can be reversed locally.

**Adoption/payment:** reduced preparation effort and visible control; no assistant switch. **Alternatives:** manual redaction, Presidio-based tools, and on-device assistant execution.[20][10] **Earnable advantage:** understandable previews and templates for one document type, not perfect detection.

**Cross-provider:** irrelevant. **Prototype:** local text-only processing with rules and an explicit review screen. **Dependencies/costs:** local storage, parsing, entity detection and packaging; security maintenance exceeds inference cost.

**Strongest failure:** trust requirements exceed the small team's credibility, or redaction destroys utility. **Cheap falsifier:** compare manual and prototype preparation on ten consented documents, counting missed disclosures and total time. Presidio explicitly warns that automated detection cannot find everything.[20]

### 6. Portable case handoff for community organisations

**User/job:** volunteers or advisers pass an unresolved administrative case between shifts. **Experience:** a person receives a readable packet of supplied documents, confirmed facts, permissions, actions taken and next questions instead of repeating their story.

**Adoption/payment:** an organisation may pay for reduced re-intake and continuity; individuals need not buy an AI plan. **Alternatives:** shared case folders, forms and project workspaces such as Perplexity Projects.[9] **Earnable advantage:** one organisation's handoff conventions and collaboration with its staff.

**Cross-provider:** irrelevant. **Prototype:** structured intake form, attachment checklist, export and named handoff; an LLM is optional. **Dependencies/costs:** access control, consent, redaction and retention; staff training and support.

**Strongest failure:** procurement is slow, budgets are absent, or existing case software suffices. **Cheap falsifier:** shadow eight actual handoffs and test a manual packet on the next eight; abandon if repeat questioning and missing information are unchanged. This is case state, not portable AI preferences.

### 7. Offline field capture with deferred processing

**User/job:** a small service team records site notes where connectivity is unreliable. **Experience:** photos, dictated notes and job IDs save locally; a technician later reviews the synchronized job report.

**Adoption/payment:** fewer missing job details and repeat visits. **Alternatives:** paper, offline forms, camera folders, and local assistant offerings on suitable hardware.[10] **Earnable advantage:** one service trade's forms and robust synchronization on the devices it already owns.

**Cross-provider:** irrelevant. **Prototype:** offline form and upload queue; template report without an LLM. **Dependencies/costs:** local persistence, conflict resolution, attachments and device testing; support across low-end devices can dominate.

**Strongest failure:** connectivity is not actually the bottleneck or existing forms are adequate. **Cheap falsifier:** instrument ten field jobs; reject if information loss is rare or the prototype does not prevent it. Do not position ordinary offline storage as novel AI.

### 8. Accessible form-completion companion

**User/job:** someone who finds dense interfaces difficult needs help completing a recurring institutional form. **Experience:** one question at a time, read aloud or simplified, with the original text always accessible; the user reviews the completed form before submission.

**Adoption/payment:** the institution might pay for successful completion and fewer support requests. **Alternatives:** accessible web forms, human help, and Be My AI's visual assistance.[21] **Earnable advantage:** deep support for a specific form and co-design with the affected users.

**Cross-provider:** helpful for speech and languages, not essential. **Prototype:** one non-sensitive form with keyboard and screen-reader support; scripted explanations first. **Dependencies/costs:** accessibility testing, speech integration and form maintenance; participatory design is necessary work.

**Strongest failure:** it adds friction or papers over an inaccessible underlying service. **Cheap falsifier:** compensated usability sessions on the existing form versus the companion; stop if independent completion does not improve. Do not extrapolate demand from disability prevalence.

### 9. Human reviewer cooperative for one deliverable

**User/job:** a small firm occasionally needs an expert to review a consequential output but cannot employ that expertise. **Experience:** buy a bounded review of a bilingual product catalogue; receive corrections, unresolved questions and a named reviewer.

**Adoption/payment:** pay per reviewed deliverable, with a clear scope. **Alternatives:** freelancers, agencies, and internally staffed evaluation queues such as Langfuse.[13] **Earnable advantage:** reviewer quality, scheduling reliability and specialised rubrics, not model consensus.

**Cross-provider:** irrelevant. **Prototype:** concierge matching with two vetted reviewers, a form and manual scheduling. **Dependencies/costs:** reviewer labour, quality control, disputes and confidentiality; labour is the business, not a temporary hidden subsidy.

**Strongest failure:** marketplace acquisition costs and inconsistent reviewers erase margin. **Cheap falsifier:** pre-sell five narrowly scoped reviews; reject if customers will not repurchase at a price covering reviewer pay and coordination. This is a human service-market hypothesis, not automated answer repair.

### 10. Client job-cost reconciliation for AI agencies

**User/job:** an agency must explain the cost of a client deliverable spanning model calls, tools, and human work. **Experience:** import usage and time records, attach them to a job, flag unattributed charges, and create a client-readable draft statement.

**Adoption/payment:** less administrative effort and fewer disputed charges. **Alternatives:** spreadsheets, gateway budget/account records, and observability data.[3][12] **Earnable advantage:** reconciliation rules for one agency billing model and an explainable client view.

**Cross-provider:** helpful where costs span vendors; not required for the first buyer. **Prototype:** CSV imports and explicit job tags, no payment processing. **Dependencies/costs:** usage exports, missing-data handling, currencies and reconciliation; accounting support can outweigh compute.

**Strongest failure:** fixed-fee agencies do not need itemisation, or ordinary bookkeeping solves it. **Cheap falsifier:** reconstruct one billing cycle for five agencies; stop if it reveals neither disputed spend nor material preparation time. This is cost allocation after work, not budget-aware routing.

### 11. Source-change impact alerts

**User/job:** a niche analyst maintains recurring client briefings that depend on a small set of changing sources. **Experience:** a supplier changes a specification; the alert names the affected paragraph and its owner, rather than sending another generic news digest.

**Adoption/payment:** reduce stale deliverables and rechecking. **Alternatives:** manual checks, page-change monitors, and Perplexity's advertised ongoing monitoring agents.[10] **Earnable advantage:** explicit source-to-deliverable links for one niche.

**Cross-provider:** irrelevant. **Prototype:** ten selected URLs, snapshots, text diffs, and manual affected-paragraph mapping. **Dependencies/costs:** reliable retrieval, parsers, permissions and notification filtering; noisy alerts create human costs.

**Strongest failure:** low change frequency or intolerable false alarms. **Cheap falsifier:** manually monitor a real briefing for two weeks; stop if no actionable change is found or owners ignore the alerts. Distinct from direction 3: this watches external sources rather than propagating an internally approved fact.

### 12. Independent team judgments before AI synthesis

**User/job:** a small product or design team needs to expose disagreement before committing to a decision. **Experience:** each participant privately records a recommendation and evidence; the tool reveals disagreements together, then records the final rationale and revisit date.

**Adoption/payment:** potentially better meetings and clearer decisions. **Alternatives:** forms, anonymous voting, shared documents and assistant workspaces.[6][9] **Earnable advantage:** a disciplined facilitation process and repeatable templates for a specific decision type.

**Cross-provider:** irrelevant. **Prototype:** private forms, timed reveal and decision register; AI summarisation optional. **Dependencies/costs:** access controls and reminders; little compute, considerable behaviour-change effort.

**Strongest failure:** users perceive it as meeting bureaucracy and will not pay. **Cheap falsifier:** run five actual decisions with a facilitator; stop if teams do not voluntarily repeat the process. Research on AI confidence and critical thinking motivates investigation, but does not prove this intervention works.[24]

## Comparison and shortlist

These are qualitative judgments under the stated assumptions, not measured scores. “Fast” means a manual demand test can begin within two weeks; it does not mean a production product can be built then. No direction has demonstrated willingness to pay or defensibility.

| Direction | User value if hypothesis holds | Differentiation risk | Small-team feasibility / validation | Distribution path to test | Payment rationale / potential defensibility |
|---|---|---|---|---|---|
| **1. Order amendments** | Frequent, concrete operational benefit | Medium–high: existing messaging and order tools | Good for concierge; harder for reliable automation / fast | One trade cluster, distributor or local software reseller | Owner pays for fewer corrections; trade vocabulary and integration depth could accumulate |
| **2. Exception desk** | High when incidents consume engineering time | High: runtime and observability incumbents | Moderate for read-only desk; hard for safe recovery / fast only with incident access | Automation agencies and one workflow community | Agency pays for support savings; reusable connector-specific resolution knowledge |
| **3. Fact changes** | Clear where stale facts cause repeated mistakes | High: Guru and simple spreadsheets | Good for manual mapping / fast with real changes | Coaching-centre administrators or another single local vertical | Organisation pays for fewer conflicting answers; dependency history and embedded routines |
| 4. Decision receipts | Clear on disputed deliverables | Very high: approval tools | Good / fast | Freelance and creative-agency networks | Per-project or agency subscription; weak moat unless service-specific |
| 5. Data preparation | Clear for repeat sensitive documents | High: local assistants and redaction tools | Moderate; trustworthy packaging harder / fast usability test | Specialist consultants | Team licence; earned trust and document coverage, expensive to establish |
| 6. Case handoffs | Potentially substantial social value | Medium, but case-management alternatives | Prototype easy; deployment/support difficult / partner-dependent | One NGO or adviser network | Institutional buyer uncertain; workflow relationships more valuable than AI |
| 7. Offline capture | High only in observed connectivity gaps | Very high: offline forms | Moderate / fast field test | Service contractors | Per-team software; limited defence without trade integration |
| 8. Accessible forms | Potentially high user value | High: accessible design and free assistance | Narrow form feasible / recruitment-dependent | Institution and disability partner | Institution pays, uncertain sales cycle; co-design and form coverage |
| 9. Reviewer cooperative | Clear on occasional specialist work | High: existing professional services | Concierge feasible / fast | One professional association | Per-review revenue; labour economics and reviewer network determine viability |
| 10. Job-cost reconciliation | High only with allocation disputes | High: bookkeeping and gateway records | Import prototype feasible / needs billing-cycle access | AI service agencies | Agency subscription; billing-specific integrations, modest defence |
| 11. Source-change alerts | Useful when changes trigger action | Very high: monitors and ongoing agents | Narrow prototype feasible / event-frequency dependent | Specialist analysts | Subscription; curated dependency maps, fragile if little repeat action |
| 12. Independent judgments | Plausible process benefit | High: simple forms are strong substitute | Easy / fast | Facilitators and small teams | Weak software payment case; process adoption is the primary uncertainty |

### Why these three

**Order amendments lead on observable value and a concrete nontechnical workflow.** They can be tested without convincing a business to understand AI, choose a model, or migrate its entire communication history. The principal disadvantages are local sales effort, transcription corrections, and incumbent messaging software. Select this only if real firms are reachable.

**Exception resolution leads on fit with the team's backend experience and a possible agency channel.** Its value proposition is resolution time per business incident. The critical boundary is not becoming a prettier log viewer or assuming retries are safe. Its production engineering burden is the highest of the three.

**Fact-change propagation leads on prototype simplicity and compatibility with existing assistants.** The initial version can be a structured register and dependency checklist. Guru is strong counterevidence to broad novelty; the opportunity would have to come from unusually easy setup for one small organisation type and measurable downstream completion.

Do not build all three. Attempt recruitment for the preferred segment first. If access is absent, change the validation order; do not interpret inability to recruit as evidence that a technically interesting alternative has demand.

## Two-week validation experiments

All prices and thresholds below are **proposed decision rules**, not market estimates or industry benchmarks. Record them before recruitment. Report counts alongside percentages. These small samples can reject weak hypotheses or justify a larger pilot; they cannot establish product-market fit.

For every experiment, distinguish interviews from observed work, and founder-assisted performance from unassisted performance. Record manual operator minutes, integration effort, inference/storage spend, errors, and customer attention. A paid commitment must come from an actual budget holder. Do not count praise, survey intent, free-trial signups, or a promised introduction as payment.

### A. Order amendments: five businesses, one trade, one language pair

**Recruit:** five firms that already handle spoken orders, each able to supply at least ten eligible orders or amendment sequences during the test. Recruit via a local trade contact; require the clerk and owner to participate. Choose the trade after observing examples, rather than assuming a particular sector has this behaviour.

**Days 1–3:** observe at least five baseline sequences per firm. Define an eligible sequence and record active handling time, clarification contacts, final confirmed fields, and later corrections. Obtain permission for recordings; exclude irrelevant personal material. Fix the supported SKU catalogue and language pair.

**Days 4–5:** assemble the concierge prototype: upload/forward audio, provisional order, before/after amendments, unresolved fields, and confirmation. Staff can perform transcription and matching behind the scenes, with that assistance disclosed. No automated dispatch or invoicing.

**Days 6–11:** process at least 50 eligible sequences across the firms, targeting ten per firm. Alternate comparable work between the current method and assisted method where practical. Count all correction and confirmation time. Have the clerk verify the final record against the actual agreed order; judge truth from that agreement, not from model confidence.

**Days 12–14:** offer a subsequent four-week pilot at a disclosed test price of **₹1,500 per business**, with volume and human assistance limits specified. Measure willingness to pay at that price, not hypothetical maximum willingness.

**Proposed success:** at least three of five firms use it on three separate days without prompting; at least three achieve a 30% reduction in median handling time including review; at least two budget holders pay for continuation. No material quantity, SKU, or delivery-date error may reach dispatch because of the prototype.

**Failure/stop:** fewer than two repeat users, no paid continuation, or less than 15% time improvement after accounting for corrections. Stop automated use immediately after a harmful order error and diagnose it. Intermediate results justify one narrowly targeted iteration, not expansion.

**Continue only if:** repeat behaviour and payment coexist with a credible cost path. Price minus transcription, reviewer time at a replacement wage, onboarding amortisation and support must plausibly be positive. If the service only works with extensive founder labour, evaluate it honestly as a managed service.

### B. Exception desk: three agencies with recent incidents

**Recruit:** three agencies operating client workflows on the same engine and willing to share redacted logs for a selected integration pair. Qualify on at least five recent incidents requiring investigation per agency. If qualified agencies are hard to find, that is a distribution warning.

**Days 1–3:** inspect 15 historical incidents. Separate transport failures, uncertain external writes, configuration failures, and bad generated content. Exclude the last category from this first product. Document the agency's existing steps and active investigation time; historical estimates alone do not establish savings.

**Days 4–5:** build a read-only job timeline and resolution card from exported events. Include business job ID, last confirmed side effect, evidence links, owner, and permitted next checks. Use manual destination checks before building connectors.

**Days 6–11:** have operators investigate at least ten comparable historical or live cases with and without the card, counterbalancing order and using matched cases to limit familiarity bias. Seek at least three live uses. Do not execute retries from the prototype. A developer must confirm whether a proposed recovery is safe against destination evidence.

**Days 12–14:** offer a bounded four-week pilot at **₹7,500 per agency**, covering the single workflow/integration pair and a stated support limit. Capture actual setup time and access/security objections.

**Proposed success:** two agencies use it on live incidents; median active investigation time falls at least 30% on the paired case set; two agencies pay or provide a signed, budget-approved order with a start date. All ambiguous external effects remain explicitly unresolved until evidence is obtained.

**Failure/stop:** native dashboards resolve the same cases just as quickly; setup exceeds half a developer-day per client without a reusable path; fewer than two agencies want continuation; or the tool confidently recommends duplicate side effects. No live incidents means live demand remains inconclusive, even if the historical demo works.

**Continue only if:** the buyer wants the operational resolution layer and accepts its supported boundaries. A request for generic tracing is evidence to adopt an incumbent, not to broaden Mohalla.

### C. Business-fact changes: four organisations with scheduled updates

**Recruit:** four small coaching or training organisations with an upcoming real timetable, fee, or service update. Include the owner of the source information and two staff who reuse it. If that segment cannot supply two updates within the window, select another single segment or treat the test as incomplete.

**Days 1–3:** identify 20–50 reusable facts per organisation and their known destinations. Observe one update using the existing method. Record total staff time, missed copies, contradictory responses, and questions to the information owner.

**Days 4–5:** create the register with source, owner, effective date, approval state and dependencies. Provide an export usable with the organisation's existing assistant or documents. The prototype marks destinations as pending; it does not pretend to discover every unregistered copy.

**Days 6–11:** handle two actual changes per organisation. Staff approve the new value, review the affected destinations and acknowledge completion. Audit a sample of staff answers and registered documents against the approved source. Label synthetic planted errors separately from real ones.

**Days 12–14:** ask the budget holder to buy a four-week continuation at **₹2,000 per organisation**, with a defined fact/destination limit. Conduct an unprompted final update if one occurs; do not manufacture activity to meet the retention threshold.

**Proposed success:** three of four organisations complete both change cycles; total update-and-checking time falls at least 25%; at least 90% of registered affected destinations are updated within the agreed deadline; two organisations pay. Require no increase in incorrect staff answers compared with baseline.

**Failure/stop:** fewer than two use it for the second change, no paid continuation, or maintaining the map consumes the savings. If a spreadsheet performs equally well, sell setup/maintenance only if customers pay for that service; abandon the software differentiation claim.

**Continue only if:** owners maintain the register themselves and a narrow set of integrations can remove demonstrated manual work. Success does not establish correctness of the underlying approved business policy, only accurate propagation of that approval.

## Contradictions, limitations, and adversarial checks

1. **Apparently missing audio capability was a scope misunderstanding.** respond.io's limitations page says voice-note attachments are unsupported in one section but explicitly supports reading audio transcripts elsewhere; its skills guide describes incoming audio processing.[18][27] The relevant distinction is receiving/transcribing versus sending attachments. I do not claim that incoming voice notes are a competitive gap.

2. **Large Indian samples should not be treated as national adoption estimates.** The India SME Forum report identifies its 7,835 responses as convenience-based and voluntary; its age-profile prose also conflicts with its table.[26] The prose says over 91% are aged 45–54, while the table lists 6,243 of 7,835—about 80% by calculation.[26] I excluded its adoption percentages from the opportunity sizing. CMR offers another India-specific signal, but its press release is insufficient to validate a narrow workflow market.[25]

3. **Benefit evidence is not spending evidence.** OECD reports perceived employee-performance gains more frequently than revenue gains among SME adopters.[22] My inference: a useful tool can still fail to earn a subscription. Measure buyer behaviour and total costs rather than using adoption as a proxy for payment.

4. **Grounding, ownership, and truth are different.** Google's documentation describes citations as an aid to checking responses, and Guru describes verification responsibilities and states.[11][16] The proposed products must preserve the distinction between a source-backed statement, an approved business fact, and a factually correct conclusion. Neither valid JSON nor agreement between models resolves it.

5. **The strongest alternative explanation is ordinary workflow debt.** Perhaps these buyers need a better form, register, or implementation service rather than AI. The prototypes deliberately allow that result. If deterministic software wins, use it; if existing software wins, abandon the duplicate product.

6. **The preferred directions may be service businesses.** Local onboarding, custom integrations and reviewer effort can prevent attractive software margins. Record those costs from day one. Lower token cost alone does not establish lower customer spending: customers also incur subscriptions, retries, review, setup and more usage.

7. **Incumbent expansion can erase a thin feature advantage.** Current assistant workspaces and workflow tools already cover much of the surrounding territory.[6][9][15][19] The proposed advantage must come from observed workflow fit, distribution and maintenance depth. No network effect or proprietary data advantage is established by this report.

8. **Demand remains the weakest evidence layer.** No interviews, paid tests, or customer workflow observations were performed for this report. Broad surveys and vendor documentation justify where to look; they cannot prove the named situations are underserved.

### Confidence assessment

| Conclusion | Confidence | Basis and what would change it |
|---|---|---|
| Routing, consolidation and provider controls are insufficient by themselves | High for competitive overlap; moderate for commercial conclusion | Independent vendors document overlapping capabilities.[1][2][3][4] A proprietary distribution channel or underserved procurement constraint could alter the conclusion. |
| Context, supervision and integration merit investigation | Moderate | Different populations and methods support the broad concern.[22][23][24] They do not validate the same product. |
| Order amendments are the best first test | Low–moderate | Analyst judgment about observability and recruitment cost; no direct demand evidence. Real access and baseline workflow costs could reverse the ranking. |
| Agencies will pay for a separate exception desk | Low | Engineering failure is documented; unmet workflow need and payment are not.[14] |
| Small organisations will maintain a fact-dependency register | Low | Strong incumbent overlap and untested maintenance behaviour.[16] |

## Recommendation and implications for the project

**Run one paid, narrowly scoped validation before adding production breadth.** Prefer the order-amendment experiment if five suitable firms are reachable. Otherwise, use the agency experiment if three qualified operators can provide incident evidence. The fact-change experiment is the simplest prototype, but still requires organisations with real upcoming changes.

The provisional product promise should describe the chosen job—for example, **“Turn spoken order changes into a confirmed order”**—rather than the model-selection architecture. This is a proposed positioning, contingent on the experiment.

For the initial product, prefer one approved inference provider, explicit human confirmation, and deterministic state transitions. Introduce another provider only when a measured language, availability, deployment or economic requirement warrants it. Keep provider details inside adapters and any routing decisions in backend orchestration, consistent with the existing project boundary.

Do not commit yet to an unlimited bundled subscription, a model marketplace, custom decision-model training, or a general multi-agent platform. A bounded service or workflow subscription is a testable business model; provider usage can remain a cost component. Avoid outcome guarantees until the outcome, attribution, exceptions and refund exposure are understood.

**For the academic track:** formulate a controlled question independently of the commercial choice. For example: does explicit confirmation of changed order fields reduce material amendment errors and total handling time relative to a transcript-only baseline? Or: does an evidence-linked exception timeline reduce incident investigation time without increasing unsafe recovery decisions? These proposed studies can produce meaningful systems/HCI evidence without claiming general intelligence or routing superiority. If routing remains the research objective, compare the heuristic policy against fixed-model and simple-rule baselines on held-out tasks, including routing overhead, failures, human review and uncertainty; preference scores are not correctness labels.

The next decision is whether a small group repeatedly uses and pays for one of these jobs. A positive result justifies revising the product context and implementation plan. A negative result justifies stopping that direction while preserving the prototype as a research foundation.

## Sources

Scores assess suitability for the claim used, not universal trustworthiness. Official documentation is Tier A for documented behaviour, not for effectiveness. Vendor landing pages are Tier C for benefits; primary research summaries are limited to what they report. All links were inspected on 13 November 2026.

1. [OpenRouter — Auto Router](https://openrouter.ai/docs/guides/routing/routers/auto-router) — official docs, A, 5/5.
2. [Vercel — AI Gateway provider routing and fallbacks](https://vercel.com/docs/ai-gateway/models-and-providers/provider-options) — official docs, A, 5/5.
3. [LiteLLM — Budgets and rate limits](https://docs.litellm.ai/docs/proxy/users) — official docs, A, 5/5.
4. [Poe — Purchases FAQs](https://help.poe.com/hc/en-us/articles/19945140063636-Poe-Purchases-FAQs) — official help, A, 4/5.
5. [TypingMind Teams — Manage chat models](https://custom.typingmind.com/features/manage-chat-models) — vendor product page, C, 3/5.
6. [OpenAI — Projects in ChatGPT](https://help.openai.com/en/articles/10169521-projects-in-chatgpt) — official help, A, 5/5.
7. [Anthropic — What are projects?](https://support.claude.com/en/articles/9517075-what-are-projects) — official help, A, 5/5.
8. [Google — Connected Apps in Gemini](https://support.google.com/gemini/answer/13695044?hl=en) — official help, A, 5/5.
9. [Perplexity — Projects](https://www.perplexity.ai/en-GB/hub/products/projects) — vendor product page, C, 3/5.
10. [Perplexity — Teammates, local Computer and Voice mode](https://www.perplexity.ai/changelog/teammates-fully-local-computer-on-mac-and-voice-mode) — first-party release notes, B, 4/5; dated 6 November 2026.
11. [Google — Use chat in Gemini Notebook](https://support.google.com/gemininotebook/answer/16179559?hl=en) — official help, A, 5/5; reached through the NotebookLM help URL.
12. [Langfuse — Sessions](https://langfuse.com/docs/observability/features/sessions) — official docs, A, 5/5.
13. [Langfuse — Annotation queues](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues) — official docs, A, 5/5.
14. [Inngest — Durable execution best practices](https://www.inngest.com/docs/durable-execution/best-practices) — official docs, A, 5/5.
15. [n8n — Human-in-the-loop for tools](https://docs.n8n.io/build/integrate-ai/ai-examples/human-in-the-loop-for-tools.md) — official docs, A, 5/5.
16. [Guru — How content is verified](https://help.getguru.com/docs/verifying-and-unverifying-cards) — official help, A, 5/5.
17. [Filestage — Verify that feedback has been met](https://help.filestage.io/en/articles/9113215-how-to-verify-that-everyone-s-feedback-has-been-met) — official help, A, 5/5.
18. [respond.io — Using AI Skills](https://respond.io/help/ai-skills/using-ai-skills) — official help, A, 5/5.
19. [Intercom — Human-in-the-loop approvals for Fin Procedures](https://www.intercom.com/help/en/articles/14468561-human-in-the-loop-approvals-for-fin-procedures) — official help, A, 5/5.
20. [Presidio — Overview and limitations](https://presidio.dataprivacystack.org/) — project docs, A, 5/5; reached through Microsoft's former documentation URL.
21. [Be My Eyes — Be My AI](https://www.bemyeyes.com/bme-ai/) — vendor/service product page, C, 3/5.
22. [OECD — Generative AI and the SME Workforce](https://www.oecd.org/en/publications/generative-ai-and-the-sme-workforce_2d08b99d-en.html) — primary survey report, A, 5/5; abstract and executive summary reviewed, not the complete 53-page report.
23. [Stack Overflow — 2026 Developer Survey: Knowledge](https://survey.stackoverflow.co/2026/knowledge) — primary survey results, A, 4/5; question-specific respondent bases, not a population census.
24. [Lee et al. — The Impact of Generative AI on Critical Thinking](https://www.microsoft.com/en-us/research/publication/the-impact-of-generative-ai-on-critical-thinking-self-reported-reductions-in-cognitive-effort-and-confidence-effects-from-a-survey-of-knowledge-workers/) — CHI 2025 primary research publication summary, A, 4/5; abstract reviewed, not a full-paper replication or methods audit.
25. [CMR — MSME digital readiness study](https://cmrindia.com/2025/06/24/67-of-msmes-demonstrate-digital-readiness-across-core-and-advanced-technologies-finds-cmr-study/) — primary survey press release, B, 3/5; limited methodological disclosure and promotional framing.
26. [India SME Forum — Digitalisation report card 2025](https://indiasmeforum.org/digishaastra/assets/docs/Final-META-Report-Card-2025.pdf) — primary survey report, C, 2/5 for quantitative inference; convenience sample and internal inconsistency. Used only for the evidence-quality discussion.
27. [respond.io — Known limitations and workarounds](https://respond.io/help/ai-agents/ai-agents-known-limitations-and-workarounds) — official help, A, 5/5; read in conjunction with source 18.

## Research metadata

- **Mode:** standard, single agent.
- **Core sub-questions:** four; twelve product hypotheses evaluated.
- **Search queries executed:** 32 across eight batches, followed by targeted page reads and within-page checks.
- **Search/read/refinement rounds:** three: landscape; user evidence and adjacent products; counterexamples and scope verification.
- **Evidence base cited:** 27 distinct web sources: 21 Tier A, two Tier B, four Tier C. Additional search results were screened but not used as evidence.
- **Reading depth:** source pages and relevant documentation bodies were opened, not merely search snippets. Long documentation pages were inspected by relevant sections; OECD and CHI findings use their primary summaries, and the India SME Forum report was inspected in selected sections. A full-text review of every cited long report was not performed.
- **Source concentration:** no parent domain supplies more than two of the 27 cited sources.
- **Geography:** India-specific evidence plus OECD coverage including Europe, Japan, Korea and Canada; global English-language product documentation. Specific local-language demand remains unvalidated.
- **Subagents:** zero, as appropriate to standard mode.
- **Adversarial review:** self-review against named incumbents and failure cases; no independent reviewer.
- **Direct customer evidence / product testing:** none; validation experiments are proposed, not completed.
- **Citation audit:** numbered citations and source entries checked for missing/orphan references.
