# Roadmap (after the skeleton)

Do not start these until the user-goal loop works and the registry/adapter boundaries are real.

| Order | Module | Why it waits |
| --- | --- | --- |
| 1 | Auth / users | Production identity; not needed to prove routing |
| 2 | Second provider + fallback | Reliability after a single route works |
| 3 | Evaluation experiments | Research slice on recorded runs/traces |
| 4 | Tools, agents, multi-step workflows | Core product later; explodes skeleton scope |
| 5 | Developer API keys / capability API | Second user group after the consumer loop |
| 6 | Production hardening | Rate limits, billing, CI, secrets, observability stack, deploy |

## Skeleton vs later

The skeleton may leave an `auth` package as a boundary comment. Prefer documenting later modules here over empty packages that do nothing.

## North star (unchanged)

Users ask for outcomes, not models. New capabilities should join the registry without forcing users to relearn the product.
