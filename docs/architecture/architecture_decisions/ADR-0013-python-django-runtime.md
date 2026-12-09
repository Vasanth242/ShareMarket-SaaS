# ADR-0013 — Python / Django runtime selection

**Status:** Accepted (Phase 2)

## Context
The project requires a stable, supported runtime. The only interpreter available on the development
machine is **Python 3.15.2**. Django 5.2 is an LTS release; as of writing, Django 6.0/6.1 are newer.
Selecting "newest" is not the goal; selecting a stable, well-supported baseline is.

## Decision
- **Django 5.2.19 (LTS)** — long-term support, stable, widely deployed.
- **djangorestframework 3.18.3** and **django-cors-headers 4.9.0**.
- Development ran on **Python 3.15.2**, verified by actually installing and running Django
  (`manage.py check`, `migrate`, `test` all succeeded).
- Because Django 5.2 *officially* supports Python 3.10–3.13, **Python 3.15 is beyond its official
  support window**. CI therefore tests **Python 3.12 and 3.13** on Windows and Linux.
  Deployment should use **Python 3.12 or 3.13**.

## Evidence
- `Django==5.2.19` imports and runs on Python 3.15.2 (system check clean; 18 tests pass).
- No 3.15-specific code was written; only standard library + Django APIs are used.

## Consequences
- LTS stability and broad dependency compatibility.
- A documented, honest gap: local dev interpreter is ahead of Django 5.2's official matrix.
- Revisit when a Django LTS officially supports 3.15+ (e.g., a future 6.x LTS), then bump under a
  controlled upgrade with regression tests.
