# UI design and interaction conventions

This is contributor guidance for evolving the product UI. It is separate from public instructions about using the product.

## Visual identity

Use the alabaster canvas, deep pine actions and jade accents from the web theme. The public docs map the same palette to Starlight and load the same local Inter font. The homepage uses a composer-led hero, task examples, an explanation of the flow, product benefits, an API introduction and an FAQ. Keep the workspace directly accessible rather than placing large illustrations ahead of it. The product UI uses self-hosted variable Inter through `next/font/local`, sourced from the locked `@fontsource-variable/inter` package with swap loading and fallback metrics. Georgia italic provides restrained editorial emphasis. The hero uses a medium Inter weight with proportional tracking and responsive sizing. Keep the supplied SVG wordmark lettering intact; it is independent of the interface font.

Use the supplied assets in `apps/web/public/brand/ai-mohalla-43-option-05-logo-kit/` and follow that package's README. Keep logo proportions and clear space intact. Header/footer use `svg/lockup-horizontal-charcoal.svg` at the size defined in the current header and footer styles; metadata uses the supplied browser and Apple touch icons from `favicons/`. The documentation site copies the matching charcoal/white lockups into `apps/docs/src/assets` and favicon/touch icons into `apps/docs/public/brand`; keep those copies synchronized when the kit changes.

## Themes and motion

The web app offers System, Light and Dark through a styled appearance popover with SVG icons, pressed states, arrow-key navigation, Escape dismissal and outside-click dismissal. `mohalla-theme` stores an explicit preference locally; System follows the OS using CSS media queries. Shared line icons live in `apps/web/app/components/ui-icon.tsx`; use these SVGs rather than text glyphs for interface icons. Inline prompt starters populate and focus the hero composer without submitting. A small layout bootstrap applies saved preferences before paint, with a CSS fallback when storage is unavailable. Use semantic CSS variables for every surface and state, including errors and results. Dark mode uses the supplied white logo and obsidian pine surfaces. The independent docs site uses a styled `ThemeSelect.astro` override with matching SVG icons and keyboard/dismissal behavior, preserving Starlight’s `starlight-theme` storage and system preference handling. Its desktop header uses equal outer columns to center search in the viewport; mobile retains Starlight’s search and navigation behavior.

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


## Integrated workspace v0.1

The public homepage hands task drafts to `/app`. Workspace navigation and the Open workspace action accept an empty draft; only task execution requires text. Authenticated navigation contains New task, Task history and Experiment Labs, with account/appearance controls in a common header. A desktop sidebar becomes a modal drawer below 760px; Escape dismisses it and returns focus. The app uses semantic color tokens, the supplied logo assets and the local Inter font.

| Screen | Main content and states |
| --- | --- |
| `/app` | Goal composer, priority controls, starters; draft, submitting, validation/connection error, ambiguous-response status check |
| `/app/history` | Paginated owned task cards; loading, empty, error/reload, populated |
| `/app/tasks/[id]` | Stored goal/answer, copy, details, explicit comparison draft; running, success, failed/unknown, legacy missing metadata, not found |
| `/app/labs` | Paginated comparisons; empty/new comparison, loading, error, saved results |
| `/app/labs/new` | Task → candidates → review; explicit counts/limits, mock/live notice, unsupported/unavailable configuration error |
| `/app/labs/[id]` | Call counts and per-output status; queued, running, partial, succeeded, failed, cancelled, interrupted; assessment/check history and export |

Shared UI primitives are heading, status badge, notice, output/copy controls, metadata details, history cards and assessments. Outputs are rendered as text, never injected HTML. Different execution/evaluation states must remain distinct. Full outputs are side by side above 1100px; below that, keyboard-operable candidate tabs prevent squeezed columns. Repetitions remain individually inspectable.

The task interface never asks for models. Labs deliberately does, previews the effective user prompt, and discloses adapter-level system/sampling differences. Duplicate comparison and Compare this task create drafts, not executions. Auth redirects preserve only validated internal `/app` destinations. Drafts use session storage; ownership changes/sign-out clear account-related draft state. Theme preference is independent.

Acceptance checks include 390px mobile overflow, drawer Escape/focus, candidate tabs, long output wrapping, dark/light appearance, saved-task reopening, explicit mock labels and preserved partial results. Remaining independent-user testing is tracked in Plan 02.

## Compact workspace and navigation

The workspace has a small heading, an auto-growing composer, four lightweight prompt shortcuts and up to three recent owned tasks. Use 16px input/output text, 14–15px controls/body support and 13px metadata; avoid decorative microcopy, large introductory artwork and stacked action panels. Mobile uses two columns of prompt shortcuts and compact chrome with 44px touch targets. Desktop Enter submits, Shift + Enter inserts a newline, and IME composition does not submit. Coarse-pointer devices retain Enter for new lines; the Send task icon submits.

Task submission immediately shows the submitted goal and an honest waiting indicator. Internal navigation uses Next.js client routing. A bounded, account-shell-scoped in-memory cache hands the POST result to the saved task page, avoiding a document reload and redundant fetch. Reopening an uncached saved task still checks the API; running tasks poll their saved status. The cache is cleared when the workspace shell unmounts, and is not browser-persisted.

Saved results offer copy and expandable Execution details. The inline refinement composer sends a new run with explicitly bounded prior goal/answer context; its instruction draft is scoped to the parent task, preserved through sign-in and cleared on owner changes/sign-out. There is no automatic conversation memory. Long submitted goals collapse behind View full request. UI-generated refinement envelopes show the latest instruction and expose their complete submitted text under Included context; history uses the same presentation. Failed runs retain edit-and-retry. Labs keeps explicit candidate selection separate.

Use 180–220ms opacity/4px entrance transitions, a small waiting-dot animation and subtle focus feedback. Motion runs only when reduced motion is not requested. Never fabricate tool steps or stream a completed response character by character.
