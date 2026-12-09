# ADR-0012 — Product-register dark trading UI

**Status:** Accepted

## Context
The UI must feel like a professional trading SaaS, not scripts-with-a-UI. Prior "approved direction"
was referenced but not present in-repo, so it is established here.

## Decision
Product register, dark-theme-first. Composition follows the work: Monitor (dashboards), Compare
(trades/orders/history), Configure (settings). Refuse generic AI reflexes (purple-blue gradients,
glassmorphism, card grids). Restrained accent (teal/cyan), OKLCH palette, tabular numeric font,
non-color state redundancy, 9-state components, accessible focus/keyboard.

## Consequences
- Distinctive, credible product UI.
- Higher bar for component consistency.
- Documented in `docs/ui/ui_design.md` + `design_system.md`.
