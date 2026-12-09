# ADR-0001 — Modular monolith + separate strategy workers

**Status:** Accepted

## Context
The platform must be extensible and multi-user, but premature microservices add operational cost.

## Decision
Build a modular monolith (Django) with clear app boundaries, and run strategy execution in
separate, supervised OS processes.

## Consequences
- Simple deployment; strong transactional consistency for platform data.
- Strategy isolation at process level; a crashing strategy doesn't take down the API.
- Boundaries must be enforced by convention + code review.
