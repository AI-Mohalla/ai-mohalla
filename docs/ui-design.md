# UI design and interaction conventions

This is contributor guidance for evolving the product UI. It is separate from public instructions about using the product.

## Visual identity

Preserve the warm cream canvas, charcoal text, olive accents, restrained peach/lavender/yellow surfaces and neighborhood-inspired capability illustrations. System sans-serif supports readable content and controls; Georgia italic provides editorial emphasis.

Use the supplied assets in `apps/web/public/brand/ai-mohalla-43-option-05-logo-kit/` and follow that package's README. Keep logo proportions and clear space intact. Header/footer use `svg/lockup-horizontal-charcoal.svg` at a minimum width of 180px; metadata uses the supplied browser and Apple touch icons from `favicons/`. The documentation site copies the matching charcoal/white lockups into `apps/docs/src/assets` and favicon/touch icons into `apps/docs/public/brand`; keep those copies synchronized when the kit changes.

## Readability and access

Typography variables in `apps/web/app/globals.css` keep body copy at 16–18px, supporting text/controls at 14px and compact labels at 12px. Keep secondary text legible against pastel surfaces. Do not shrink text on mobile to make content fit; wrap or stack layouts instead.

Preference buttons have a distinct selected state and are at least 46px tall on desktop and 48px on mobile. Main actions are about 50px tall; copy/recovery actions have 44px minimum targets. Maintain keyboard focus, field labels, a skip link, live status feedback and reduced-motion support.

## Goal interaction

- Keep the goal composer as the main task. Users choose priorities; the backend chooses the capability.
- Starter cards fill and focus the composer without submitting automatically.
- Reject empty goals, show the length limit and prevent duplicate submissions while loading.
- Clear stale results for a new submission while preserving the user's goal for error recovery.
- Distinguish loading, connection/validation errors and a completed failed run.
- Clearly label mock output as a demo. Provide copy support and expandable selection/execution details.
- Describe cost as a relative tier, not a bill. Do not imply fallback, evaluation or workflows ran when they did not.

## Review after changes

Build the frontend, then check desktop, tablet and narrow mobile layouts for overflow, clipped labels and cramped controls. Exercise starter prompts, all preference states, loading/errors, copy and trace expansion. A successful build alone does not verify those interactions.
