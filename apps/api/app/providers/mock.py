from collections.abc import AsyncIterator

from app.providers.base import CompletionRequest, CompletionResult, TokenUsage


class MockAdapter:
    key = "mock"

    async def stream(self, request: CompletionRequest) -> AsyncIterator[str]:
        result = await self.complete(request)
        words = result.text.split(" ")
        for idx, word in enumerate(words):
            yield word + (" " if idx < len(words) - 1 else "")

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        sys_hint = (request.system_prompt or "").lower()
        header = f"[mock · {request.capability_name} · {request.model_id}]"

        if "wf_role:reviewer" in sys_hint:
            prompt_lower = request.prompt.lower()
            has_revision = (
                "rate limiting" in prompt_lower
                and "pii encryption" in prompt_lower
                and "audit log" in prompt_lower
            )
            if has_revision:
                body = (
                    '{\n'
                    '  "status": "approved",\n'
                    '  "score": 9.4,\n'
                    '  "summary": "[mock] Implementation plan addresses verification rate limiting, PII encryption, and audit logging.",\n'
                    '  "feedback": "Approved for delivery."\n'
                    '}'
                )
            else:
                body = (
                    '{\n'
                    '  "status": "rejected",\n'
                    '  "score": 6.2,\n'
                    '  "issues": ["Missing identity verification rate limiting", "Missing PII encryption boundary", "Missing moderation audit log"],\n'
                    '  "feedback": "Revise implementation plan to add rate limiting on KYC checks, PII encryption at rest, and immutable moderation audit logs."\n'
                    '}'
                )
        elif "wf_role:developer" in sys_hint:
            prompt_lower = request.prompt.lower()
            if "revise implementation plan" in prompt_lower or "rejected" in prompt_lower:
                body = (
                    "### Revised Implementation Plan & Starter Module Specs (Mock — Revision Addressed)\n"
                    "- **Security Hardening Applied**: Added rate limiting on identity verification endpoints, field-level PII encryption boundary, and immutable moderation audit logs.\n"
                    "- **Backend Modules**: `auth_kyc.py` (with rate limiter), `profiles_encrypted.py` (with PII encryption), `matchmaking.py`, `audit_log.py`.\n"
                    "- **Frontend Views**: Onboarding, verified profile cards, preference search, consent-gated chat.\n\n"
                    f"_Incorporated feedback & architecture_: {request.prompt[:260]}"
                )
            else:
                body = (
                    "### Initial Implementation Plan & Starter Artifacts (Mock)\n"
                    "- **Modules Outlined**: Profile CRUD, partner preference filter queries, match suggestions, messaging routes.\n"
                    "- **Note**: This mock developer node generates implementation plans and starter code outlines rather than deploying a live portal.\n\n"
                    f"_Upstream architecture_: {request.prompt[:240]}"
                )
        elif "step:research" in sys_hint or "wf_role:researcher" in sys_hint:
            body = (
                "### Research Findings (Mock)\n"
                "- **Domain Scope**: Identified core user journeys, trust & safety requirements, verification flows, and competitive differentiators.\n"
                "- **Key Requirements**: Profile onboarding, partner preference filters, verified identity/KYC checks, privacy-preserving messaging, and admin moderation.\n"
                "- **Technical Constraints**: High read-to-write ratio on search, strict PII access control, and responsive mobile-first UX.\n\n"
                f"_Prompt context analyzed_: {request.prompt[:220]}"
            )
        elif "step:architecture" in sys_hint or "wf_role:architect" in sys_hint:
            body = (
                "### System Architecture Plan (Mock)\n"
                "- **Frontend**: Next.js App Router with role-based onboarding, filterable match discovery, and encrypted chat views.\n"
                "- **Backend API**: FastAPI modular services (Auth/Verification, Profiles, Matchmaking Engine, Messaging, Moderation).\n"
                "- **Data Model**: PostgreSQL tables for `users`, `profiles`, `preferences`, `matches`, `conversations`, `verification_docs`, and audit logs.\n"
                "- **Input Context Synthesized**: Incorporated upstream research findings directly into bounded domain modules.\n\n"
                f"_Upstream excerpt_: {request.prompt[:260]}"
            )
        elif "step:synthesis" in sys_hint or "step:writing" in sys_hint:
            body = (
                "### Technical Implementation Plan (Mock)\n"
                "Synthesizing the research and architecture outputs into an execution roadmap:\n\n"
                "1. **Phase 1 — Core Identity & Profiles**: Implement account verification, profile schema, and privacy controls.\n"
                "2. **Phase 2 — Search & Compatibility**: Build indexed preference matching and curated recommendation feeds.\n"
                "3. **Phase 3 — Safe Communication**: Add consent-gated messaging, reporting, and moderation workflows.\n"
                "4. **Phase 4 — Hardening & Launch**: Add rate limits, audit logging, and automated integration tests.\n\n"
                "Configure `PROVIDER_MODE=live` with provider credentials to run live models."
            )
        elif "step:analysis" in sys_hint or "step:review" in sys_hint:
            body = (
                "### Verification & Analysis Summary (Mock)\n"
                "- Reviewed prior outputs for consistency, edge cases, security boundaries, and completeness.\n"
                "- Confirmed core requirements are addressed with explicit validation and failure-handling recommendations.\n\n"
                f"_Reviewed context_: {request.prompt[:220]}"
            )
        else:
            body = (
                f"I would work on this goal:\n{request.prompt}\n\n"
                "Set PROVIDER_MODE=live and configure provider credentials to use a live model."
            )

        return CompletionResult(
            text=f"{header}\n\n{body}",
            usage=TokenUsage(input_tokens=0, output_tokens=0, total_tokens=0),
            is_mock=True,
        )
