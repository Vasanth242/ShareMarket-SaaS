# Broker Architecture

## Goal
Platform is **not** coupled to a single broker. Strategies use a platform `BrokerClient` interface;
broker-specific quirks live only in adapters.

## `BrokerClient` interface (capabilities)
| Method | Purpose |
|---|---|
| `authenticate()` / `refresh_session()` | session lifecycle |
| `get_quotes(instruments)` | latest quotes |
| `get_instruments()` | instrument metadata |
| `place_order(order) -> BrokerOrderResult` | submit |
| `modify_order(order_id, changes)` | modify |
| `cancel_order(order_id)` | cancel |
| `get_order(order_id)` / `get_orders()` | order status |
| `get_positions()` / `get_holdings()` | positions |
| `get_funds()` / `get_account()` | funds/account |
| `health()` | connectivity state |

All responses are normalized into platform dataclasses (`NormalizedOrder`, `NormalizedPosition`,
`NormalizedFunds`, `BrokerError`). Broker SDK errors are translated into a fixed error taxonomy
(`AUTH`, `NETWORK`, `TIMEOUT`, `REJECTED`, `RATE_LIMIT`, `VALIDATION`, `UNKNOWN`).

## Implementations
- **ZerodhaBroker** — adapter over `kiteconnect`. Session/access-token lifecycle handled in adapter.
- **SimulatedBroker** — deterministic in-memory/paper broker used for all tests and paper trading.
  Supports configurable fills, rejections, partial fills, timeouts.

## Credential handling
- Credentials stored **encrypted** (`BrokerConnection.credentials_enc`, Fernet) with a key from
  env/KMS, separate from the DB.
- API tokens are **recoverable** (encrypted, not hashed) because they must be replayed to the broker.
- Passwords/hashes only where a value must never be recovered.
- Never logged, never returned to the frontend; UI shows masked hints only (`••••1234`).
- Rotation/reauthorization supported; disconnection clears sessions.

## Connection lifecycle
`UNCONNECTED → AUTHENTICATING → CONNECTED → EXPIRED/INVALID → REAUTH_REQUIRED`
A connection test action probes `health()` without exposing secrets.

## Separation rules
- Strategies depend on `BrokerClient`, never on `kiteconnect`.
- Only the `brokers` app imports broker SDKs.
- Execution orchestrator is the sole caller of order-mutating broker methods (strategies request
  orders via `ctx.execution`), preserving risk + idempotency.

## Future brokers
Add an adapter + register it in the broker catalogue; no strategy or core changes required.
