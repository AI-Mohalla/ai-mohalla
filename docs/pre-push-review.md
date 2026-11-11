# Pre-push review — 2026-11-11

The current changes are ready for a code push as the documented development skeleton. No commit or push was performed.

## Issues fixed

- Goal validation now trims before checking length, rejecting whitespace-only requests.
- Tests force in-memory SQLite and the mock provider before application imports, so a developer's `.env` cannot trigger hosted database access or paid model calls. Client overrides and engines are cleaned up after tests.
- Database configuration uses parsed hosts, supports both Postgres URI aliases, preserves encoded passwords and explicit SSL settings, and adds SSL to Supabase database hosts when absent. Environment-file discovery no longer depends on the working directory.
- Alembic escapes literal percent signs for ConfigParser, allowing URL-encoded passwords. Migration tests cover offline Postgres SQL generation and SQLite upgrade/schema check/downgrade/upgrade.
- Unavailable capabilities and provider configuration/execution failures return saved failed runs when the database is available. Unexpected exception details are not returned to the client. Persistence failures return HTTP 503 rather than reporting an unsaved success.
- Provider responses are checked for invalid JSON, missing choices, null/empty content, HTTP errors, timeouts and network failures.
- Registry reads and run persistence are offloaded from the async event loop. Capability reads have deterministic ordering.
- Setup instructions now use separate terminal sessions, describe the default SQLite setup, and explain the initial-migration/startup-table-creation distinction. Secret and SQLite sidecar ignore rules were extended.

## Dependency updates

- Next.js lockfile: **15.5.27 → 15.5.29**, within major version 15. The prior release was affected by published image-optimization and Server Action advisories. [Next.js advisory](https://github.com/vercel/next.js/security/advisories/GHSA-2464-fhr4-w9xw).
- Transitive PostCSS: **8.4.31 → 8.5.32**, enforced by a pnpm override. Published source-map file disclosure affected older releases. [PostCSS advisory](https://github.com/postcss/postcss/security/advisories/GHSA-r28c-9q8g-f849).
- Backend certifi lockfile: **2026.7.22 → 2026.10.23**, removing the affected CA roots. [certifi advisory](https://github.com/certifi/python-certifi/security/advisories/GHSA-6q48-6c7w-9gw2).

## Verification

| Check | Result |
| --- | --- |
| Backend `python -m pytest -q` using the synced virtual environment | 48 passed |
| Frontend production build, including TypeScript checks | Passed on Next.js 15.5.29 |
| Frontend `pnpm audit --prod --json` | No known advisories |
| Backend pip-audit of the complete exported production lockfile | No known vulnerabilities |
| Migration upgrade/check/downgrade/upgrade on disposable SQLite | Passed in the test suite |
| Offline Postgres migration with an encoded password | Passed in the test suite |
| Eligible-file secret-pattern and active/external SVG scan | No findings |
| `.env`, local database, virtual environment and build-output ignore checks | Passed |
| `git diff --check` | Passed |

The frontend build used an isolated copy of the current source with the installed locked dependencies, avoiding interference with an existing development server's `.next` cache. Dependency audits cover production dependencies and report known advisories at audit time; they are not a general security guarantee. The secret scan is a targeted pattern check of tracked and nonignored untracked files, not a full Git-history audit.

## Remaining limits

- Live Supabase and model-provider calls were not exercised during this review. The previously diagnosed Supabase tenant/user error requires the correct project connection URI; no local credentials were changed.
- Tests emitted one dependency deprecation warning about Starlette TestClient's httpx integration. It does not fail tests. Moving the test client to a new HTTP library should be a separate dependency change.
- This remains a development skeleton: authentication, rate limiting, real evaluation, fallback workflows and production deployment are outside its current scope.
- Startup `create_all()` is a development convenience. Apply migrations before starting a fresh database; do not apply the initial migration over existing untracked tables without reviewing the schema and migration history.

Include the new tests, brand assets, project instructions and documentation alongside tracked edits when preparing the commit. They are currently untracked. Both dependency lockfiles must be included with their updates.
