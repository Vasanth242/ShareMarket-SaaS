# ADR-0011 — CI matrix + dependency/static scanning

**Status:** Accepted

## Context
Cross-platform support and security scanning must be continuous.

## Decision
CI (GitHub Actions) across Windows and Linux: install, format, lint, static analysis, backend tests,
frontend tests, `pip-audit`, `npm audit`, migration checks, build validation. No automatic deploy of
live trading from unreviewed branches.

## Consequences
- Early cross-platform regressions caught.
- Slightly longer CI duration.
- Documented in `docs/development/testing.md` and roadmap.
