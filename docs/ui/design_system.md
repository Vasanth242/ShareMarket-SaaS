# Design System

Tokens below are implemented as CSS custom properties and Tailwind theme entries in
`design-prototype/`; the production frontend reuses them.

## Color (OKLCH, dark-first)
| Token | Value | Use |
|---|---|---|
| `--bg` | `oklch(0.16 0.012 250)` | app background |
| `--surface` | `oklch(0.21 0.014 250)` | panels/cards |
| `--surface-2` | `oklch(0.25 0.016 250)` | raised rows/headers |
| `--border` | `oklch(0.32 0.02 250)` | dividers/borders |
| `--text` | `oklch(0.93 0.01 250)` | primary text |
| `--text-muted` | `oklch(0.70 0.02 250)` | secondary text |
| `--accent` | `oklch(0.78 0.13 190)` | interactive accent (teal) |
| `--accent-strong` | `oklch(0.68 0.15 190)` | hover/pressed |
| `--profit` | `oklch(0.76 0.16 150)` | positive P&L |
| `--loss` | `oklch(0.68 0.19 25)` | negative P&L |
| `--warn` | `oklch(0.80 0.15 75)` | warnings |
| `--info` | `oklch(0.75 0.12 240)` | informational |

Neutrals are tinted toward the cool hue (chroma < 0.02). Financial color is **never the sole
signal** — pairs with `+/−`, arrows, or icons. Contrast verified for body text and controls.

## Typography
- UI: system stack (`-apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif`).
- Numeric/tabular: `"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`
  with `font-variant-numeric: tabular-nums` for all figures/tables.
- Scale (ratio ≥1.3): 12 / 13 / 14 / 16 / 20 / 26 / 34 px. Line-height: tight for headings,
  1.5 for body; light-on-dark gets extra line-height + slight letter-spacing.

## Spacing (4px base, 1-4-9 rhythm)
`4, 8, 12, 16, 24, 36, 48, 64` px. Use 16 for component padding/gaps, 36 for section breaks.

## Radius & borders
`--radius-sm: 4px`, `--radius: 6px`, `--radius-lg: 8px`. Borders 1px `--border`.

## Elevation
Minimal: subtle border + slight surface lift. No drop-shadow stacks. Overlays use a focused scrim.

## Motion
- Entrances: 3-beat (scale 0.98→1.0, fade) ~180-240ms, decelerate.
- Exits ~70% of entrance duration. Animate `transform`/`opacity` only.
- `prefers-reduced-motion`: disable non-essential motion.

## Focus & interaction
- `:focus-visible` ring: 2px `--accent`, 2px offset, on all interactive elements.
- Touch targets ≥44px. Native elements first (`button`, `a href`).
- 9 states per component (idle/hover/active/focus/loading/empty/error/disabled/overflow).

## Status semantics
`ACTIVE` (profit/green-ish with text), `PENDING` (info), `EXPIRED/CANCELLED` (muted), `SUSPENDED/FAILED`
(loss), `RUNNING` (accent), `PAPER` (info chip), `LIVE` (warn/loss chip + text). Always text + icon.
