# Project orientation

Before substantial work, read `docs/project-context.md` for the implementation map, request flow, configuration, verification baseline, and observed gaps. It is a dated snapshot; verify relevant code before relying on it.

Use `AI_Mohalla_Application_Context.md` as the product source of truth and `docs/architecture/modules.md` for module boundaries. Current scope is `docs/plans/00-skeleton.md`; later features are in `docs/roadmap.md`.

Users ask for outcomes, not models. Keep routing in backend orchestration and provider details inside adapters. Preserve existing uncommitted work and never expose `.env` secrets.
