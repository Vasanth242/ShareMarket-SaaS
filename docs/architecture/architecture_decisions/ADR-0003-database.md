# ADR-0003 — SQLite (WAL) now, PostgreSQL-ready schema

**Status:** Accepted

## Context
Initial simplicity favors SQLite; long-term multi-writer/live trading needs PostgreSQL.

## Decision
Use SQLite in WAL mode with ORM-only access, UUID PKs, Decimal money, JSON config. Avoid
SQLite-specific SQL so a later PostgreSQL migration is schema-compatible.

## Consequences
- Zero-infra start; documented concurrency limits (single writer).
- Strategy workers must keep writes low (tuned heartbeats, batched events).
- Migration path (export + migrate + verify) documented; triggers defined.
