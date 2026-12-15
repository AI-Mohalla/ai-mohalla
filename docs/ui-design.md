# UI design and interaction conventions

This is contributor guidance for evolving the product UI. It is separate from public instructions about using the product.

## Visual identity

Use the alabaster canvas, deep pine actions and jade accents from the web theme. The public docs map the same palette to Starlight and load the same local Inter font. The homepage uses a composer-led hero, task examples, an explanation of the flow, product benefits, an API introduction and an FAQ. Keep the workspace directly accessible rather than placing large illustrations ahead of it. The product UI uses self-hosted variable Inter through `next/font/local`, sourced from the locked `@fontsource-variable/inter` package with swap loading and fallback metrics. Georgia italic provides restrained editorial emphasis. The hero uses a medium Inter weight with proportional tracking and responsive sizing. Keep the supplied SVG wordmark lettering intact; it is independent of the interface font.

Use the supplied assets in `apps/web/public/brand/ai-mohalla-43-option-05-logo-kit/` and follow that package's README. Keep logo proportions and clear space intact. Header/footer use `svg/lockup-horizontal-charcoal.svg` at the size defined in the current header and footer styles; metadata uses the supplied browser and Apple touch icons from `favicons/`. The documentation site copies the matching charcoal/white lockups into `apps/docs/src/assets` and favicon/touch icons into `apps/docs/public/brand`; keep those copies synchronized when the kit changes.

## Themes and motion

The web app uses a compact header toggle to switch directly between Light and Dark. Settings retains System, Light and Dark choices in compact palette-preview cards. A root `ThemeProvider` owns the shared preference for the header and Settings, persists it in `mohalla-theme`, and syncs changes between tabs; System follows the OS using CSS media queries. Shared line icons live in `apps/web/app/components/ui-icon.tsx`; use these SVGs rather than text glyphs for interface icons. Provider marks live in `apps/web/app/components/ui.tsx`, with their source licenses recorded in `apps/web/THIRD_PARTY_NOTICES.md`. Inline prompt starters populate and focus the hero composer without submitting. A small layout bootstrap applies saved preferences before paint, with a CSS fallback when storage is unavailable. Use semantic CSS variables for every surface and state, including errors and results. Dark mode uses the supplied white logo and obsidian pine surfaces. The independent docs site uses a styled `ThemeSelect.astro` override with matching SVG icons and keyboard/dismissal behavior, preserving Starlight’s `starlight-theme` storage and system preference handling. Its desktop header uses equal outer columns to center search in the viewport; mobile retains Starlight’s search and navigation behavior.

Section entrances use IntersectionObserver with a small opacity/translation transition, applied only after JavaScript initializes. Content stays visible without JavaScript or observer support. Shared easing and duration tokens keep control feedback, section entrances and surface changes consistent. Steps and benefit cards have small background/lift effects only for fine pointers with hover support; they stay informational, without pointer cursors or extra tab stops. FAQ buttons expose expanded state and control persistent answer panels using a grid-row/opacity transition in both directions; collapsed content is inert and hidden from assistive technology. Reduced-motion preferences disable transitions, entrance animations and smooth scrolling.

Public documentation links use `NEXT_PUBLIC_DOCS_URL`; the development fallback is `http://localhost:4321`. Normalize its trailing slash before appending guide paths. The docs logo returns to `PUBLIC_APP_URL` (development fallback `http://localhost:3000`); its separate Docs link and sidebar Welcome entry link to the docs homepage. Configure both apps’ public URLs before hosting. App-local `.env.example` files document these build-time settings.

## Readability and access

Typography variables in `apps/web/app/globals.css` keep body copy at 16–18px, supporting text/controls at 14px and compact labels at 12px. Keep secondary text legible against pastel surfaces. Do not shrink text on mobile to make content fit; wrap or stack layouts instead.

Preference buttons have a distinct selected state and are at least 44px tall on desktop and 46px on mobile. Workspace controls are 40px tall on desktop and at least 44px on mobile; keep visual weight compact without reducing touch targets. Maintain keyboard focus, field labels, a skip link, live status feedback and reduced-motion support.

## Goal interaction

- Keep the goal composer as the main task. Users choose priorities; the backend chooses the capability.
- Starter cards fill and focus the composer without submitting automatically.
- Reject empty goals, show the length limit and prevent duplicate submissions while loading.
- Clear stale results for a new submission while preserving the user's goal for error recovery.
- Distinguish loading, connection/validation errors and a completed failed run.
- Keep result copy feedback separate from execution errors. A New goal action clears the current result and focuses the composer.
- Clearly label mock output as a demo. Provide copy support and expandable selection/execution details.
- Describe cost as a relative tier, not a bill. Do not imply fallback, evaluation or workflows ran when they did not.

## Review after changes

Build the frontend, then check desktop, tablet and narrow mobile layouts for overflow, clipped labels and cramped controls. Exercise starter prompts, all preference states, loading/errors, copy and trace expansion. A successful build alone does not verify those interactions.

## Workspace navigation and execution states

The public composer passes the draft to Chat Mode. The workspace sidebar links Chat, Developer Mode, Templates, History, Experiment Labs, Usage & Billing, and Settings. Keep the mobile drawer keyboard-operable with Escape dismissal and focus restoration.

| Screen | Interaction to preserve |
| --- | --- |
| Chat | Keep a compact composer and conversation list. Show a pending prompt, real stream progress, the saved assistant response and its trace. Restore editable input after a submission error. |
| Developer Mode | Keep graph, library, and inspector accessible. Provide mobile pane controls and visible validation, status, and approval feedback. |
| History | Preserve distinct record types and their matching inspection pages. |
| Saved single run | Keep original request, output, detail, and comparison or refinement interactions scoped to the record and account. |
| Labs | Use side-by-side results where they fit and keyboard-operable candidate tabs on narrower screens. Preserve each repetition, partial results, and unknown usage. |

Draft actions should remain distinct from execution. Importing a template or duplicating a comparison should give the user a chance to review the result before running it. Preserve account scoping for saved records and tab-local draft state. For responsive review, include the workspace drawer, Chat composer, graph inspector, Labs tabs, long outputs, and explicit mock labels.
