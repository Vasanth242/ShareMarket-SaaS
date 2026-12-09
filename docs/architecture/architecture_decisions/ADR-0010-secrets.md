# ADR-0010 — Secrets management & display masking

**Status:** Accepted

## Context
Secrets must never leak; some secrets (broker tokens) are recoverable, others (passwords) must not be.

## Decision
Secrets via environment/`.env` (never committed). Recoverable broker credentials encrypted with a
key held separately from the DB. Passwords hashed. Display masking is a UI-only concern, never
mistaken for encryption. Secrets never logged, returned, or exposed in errors.

## Consequences
- Clear separation: hash / encrypt / mask.
- Key custody + rotation is operational.
- API and UI expose only masked hints.
