# ADR-0019 — Broker abstraction + encrypted credentials

**Status:** Accepted (Phase 6)

## Context
The platform must support multiple brokers without coupling strategies to broker SDKs, and securely
store recoverable broker credentials — while Phase 6 must not perform any live broker operation.

## Decision
- `BrokerClient` ABC + validated `AdapterMetadata` with declared/implemented/enabled/operational
  capabilities. Enabled capabilities restricted to connect/validate in Phase 6.
- Trusted, explicit `BrokerRegistry` (simulated + Zerodha skeleton built in).
- Standardized response models + error taxonomy; future operations are unsupported stubs.
- `BrokerConnection` stores only **Fernet-encrypted** credentials with a masked hint; key from
  `BROKER_ENCRYPTION_KEY` (required/validated in production).
- Connection lifecycle service with validated transitions; ownership-scoped APIs.
- Strategies receive no broker SDK/credentials; future access is mediated (not implemented).

## Consequences
- Future brokers = implement contract + register; core unchanged.
- No live calls possible: zerodha connect and all order/market ops raise unsupported; no SDK imported.
- Key custody is an operational requirement; losing the key means re-entering credentials.
- `VALIDATED` means simulated/structure validation in this phase, never a live account.
- Same-process adapter code is trusted; no sandbox.
