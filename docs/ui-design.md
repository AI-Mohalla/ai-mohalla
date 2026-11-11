# UI design direction

The interface takes the reference's warm cream canvas, mixed serif/sans typography, curved card arrangement, rounded controls, and generous spacing into AI Mohalla's own neighborhood metaphor.

## Visual language

Brand assets come from the supplied `apps/web/public/brand/ai-mohalla-05f/` package. Header and footer use the primary SVG lockup with its original proportions. Metadata references the kit's favicon, SVG/PNG browser icons, and 180px Apple touch icon.

- Cream `#fffaf1`, charcoal `#242720`, muted olive, peach, lavender and warm yellow.
- System sans-serif for controls and readable content; Georgia italic for editorial emphasis.
- Five decorative capability houses use CSS illustrations rather than external image dependencies.
- A centered page flows from introduction to the working goal composer, starting prompts, a three-step explanation, and a final workspace shortcut.

## Readability

- Body text is 16px, with 18px introductory copy and 17px desktop answer text. Mobile body and answer text stay at 16px.
- Controls and supporting text use 14px; compact section labels and tags use 12px. Shared rem-based size variables keep these consistent.
- Secondary text uses a darker olive for clearer contrast against cream and pastel surfaces. Selected preferences use a dark filled state with light text.
- Preference controls are at least 46px tall on desktop and 48px on mobile; primary actions are at least 50px tall. Copy and error-recovery actions have 44px minimum targets.
- Layouts wrap or stack before enlarged text becomes crowded. Mobile sizes do not reduce the text scale. Decorative capability cards retain readable captions rather than shrinking their labels.
- Verified in the browser at 1280px, 390px and 320px widths; checked mobile control dimensions and the absence of horizontal document overflow. Production build passed using an isolated copy of the frontend.

## Core interaction

The composer remains the primary task. Users describe a goal, choose a quality/speed/cost preference, and submit through the existing backend contract. Preferences describe priorities; the backend still owns capability selection.

Starter cards fill and focus the goal field without automatically sending a request. Submission clears stale output and disables duplicate submissions. Responses include copy support, an explicit demo indicator for mock output, and expandable routing details. Errors retain the entered goal so users can recover.

Mobile uses a two-column preference grid, stacked example cards and full-width submission controls. Keyboard focus, a skip link, field labels, preference pressed states, live feedback and reduced-motion support are included.

## Development

No UI library, font service or asset service was added. `NEXT_DIST_DIR` can override the default `.next` output directory for isolated preview builds while a development server is running. Use the same value for build and start. Preview artifacts remain under the ignored `.next` directory.
