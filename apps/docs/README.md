# AI Mohalla product documentation

Public guides for regular product users and developers consuming the API. Contributor onboarding, architecture and development decisions remain in the repository's root `docs/` folder.

## Use inside the product

The main website serves the guides at `/docs` and includes a **Docs** navigation link. Install this app’s dependencies once (`pnpm install --frozen-lockfile`), then start or build `apps/web` normally. Its command builds this app with `DOCS_BASE_PATH=/docs/`, validates the links, and copies a static snapshot to ignored `apps/web/public/docs`. No Astro server runs alongside Next.js. Restart the web dev command after editing guides to refresh that snapshot.

## Standalone authoring

Requires Node.js 22.23.4 or later and pnpm 10.19.0. From this directory:

```bash
pnpm install --frozen-lockfile
pnpm dev
```

Open http://localhost:4321. The docs site runs independently of the product/API. Search is indexed during the production build; use the preview command to verify full-text search:

```bash
pnpm check
pnpm build
pnpm preview
```

The static site is written to `dist/`. The build checks internal links, asset URLs and heading anchors. No hosting service or deployment is configured. Before publishing, set `PUBLIC_DOCS_URL` to the real site origin when building, so canonical URLs and the sitemap use that address instead of the local default. The default standalone base is `/`. Set `DOCS_BASE_PATH=/docs/` to build for the product website. `scripts/apply-base.mjs` prefixes authored root-relative links in the generated HTML; Astro handles its generated assets and runtime base. The link checker validates the selected base. Set `PUBLIC_DOCS_URL` to the website origin when producing a hosted build.

Astro can leave its server running in the background. Stop the docs preview with `pnpm exec astro preview stop`, or the development server with `pnpm exec astro dev stop`, from this directory.

## Edit guides

Content lives in `src/content/docs/`. Use Markdown for articles and MDX when a page needs Starlight components. Add a title and description in frontmatter and update the sidebar in `astro.config.mjs` for a new guide.

- `start/`: orientation and local preview setup; people with access to an existing instance can skip setup.
- `using/`: submitting goals, preferences, results/traces and examples.
- `developers/`: API integration guides, discovery, error behavior and generated reference.
- `help/`: troubleshooting and honest current limitations.

Keep regular users distinct from platform API consumers. Do not publish private contributor notes as help pages. Document implemented features and label future work. Add guide changes in the same PR as behavior changes. The selected brand files are copies of `apps/web/public/brand/ai-mohalla-43-option-05-logo-kit/`; update these copies when the source kit changes.

## Update the API contract

The backend's `app.openapi()` generates both `public/openapi.json` and `src/content/docs/developers/reference.md`. Do not hand-edit those files. First install backend dependencies with `uv sync --locked --group dev` from `apps/api`, then from this directory run:

```bash
pnpm api:generate
pnpm api:check
pnpm check
pnpm build
```

Generation imports the API without starting its lifespan, forces development/mock mode, an in-memory database URL and a blank provider key in the generator process, and makes no database/model requests. No running service or real credentials are required. Set `MOHALLA_PYTHON` to an absolute Python executable path if the backend environment is not at `apps/api/.venv`.

Commit both generated files with API changes. `api:check` fails when they drift from the current backend. Ordinary docs installs/builds use the committed files and do not require Python. Runtime errors not declared by OpenAPI are explained in the error guide and called out in the generated reference.

## Before a docs PR

Run `pnpm api:check` for API-related changes, then `pnpm check` and `pnpm build`. Preview and verify navigation, search, copy buttons, dark/light themes and narrow mobile layouts. Generated files and link checks cannot establish that a live model/provider or hosted deployment works.
