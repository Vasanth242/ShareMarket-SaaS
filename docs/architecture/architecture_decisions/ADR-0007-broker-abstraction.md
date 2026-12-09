# ADR-0007 — BrokerClient abstraction + encrypted credentials

**Status:** Accepted

## Context
Platform must not be permanently coupled to Zerodha; broker secrets are sensitive but must be
replayed to the broker.

## Decision
Define a `BrokerClient` interface with normalized responses and a fixed error taxonomy. Implement
`ZerodhaBroker` (kiteconnect) and `SimulatedBroker`. Store recoverable credentials encrypted with
Fernet (key from env/KMS, separate from DB); never log/return them.

## Consequences
- Adding a broker = adding an adapter only.
- Strategies never import broker SDKs; order mutation goes through execution layer.
- Key management is an operational requirement.
