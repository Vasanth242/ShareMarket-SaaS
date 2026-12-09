# Broker Abstraction & Connections — Implementation (Phase 6)

Broker-independent abstraction, secure credential storage, connection management, a simulated
adapter, and a Zerodha skeleton. **No live broker calls, no orders, no market data, no trading.**

## Components
- `apps/brokers/contracts.py` — `BrokerClient` ABC + `AdapterMetadata`.
- `capabilities.py` — `BrokerCapability` + Phase-6 enabled allowlist.
- `responses.py` — standardized results; future financial models are unimplemented stubs (Decimal).
- `errors.py` — standardized error taxonomy.
- `registry.py` — trusted adapter registry (explicit registration).
- `adapters/simulated.py` — harmless connection-state simulator.
- `adapters/zerodha.py` — skeleton; no kiteconnect, no network.
- `crypto.py` — centralized Fernet credential encryption.
- `models.py` / `services.py` — `BrokerConnection` + lifecycle service.
- `views.py` / `urls.py` — adapter + connection APIs.
- `management/commands/generate_broker_key.py`.

## BrokerClient contract
`metadata` (abstract); `validate_credentials_structure` (JSON-Schema, no network);
`test_connection` (raises unsupported unless implemented); `health`, `disconnect`, `cleanup`;
capability-guarded future operations (`get_account_info`, `get_quote`, `place_order`,
`modify_order`, `cancel_order`, `get_positions`, `get_holdings`) that raise
`BrokerUnsupportedOperationError` and never make network calls.

## Capability model
Each adapter declares four capability layers: **declared**, **implemented**, **enabled**,
and **operational** (`is_operational`).
- `implemented ⊆ declared`, `enabled ⊆ implemented`.
- In Phase 6 only `connect` and `validate_credentials` may be enabled. Enabling any trading or
  market-data capability is rejected at metadata validation, so the interface cannot accidentally
  enable live operations.
- Simulated: declared broad; implemented/enabled = connect + validate_credentials.
- Zerodha: declared broad; implemented/enabled = validate_credentials (local format only);
  not operational.

## Response models
`CredentialStructureResult`, `ConnectionTestResult`, `BrokerHealth`, `OperationResult`. Future
`FutureOrder/Position/Holding/Funds/Quote/AccountInfo` are minimal stubs with `IMPLEMENTED = False`;
financial values use `Decimal`. Broker-specific structures never leak to APIs.

## Error taxonomy
`BROKER_ERROR` base with codes: `AUTHENTICATION_FAILED`, `CREDENTIAL_VALIDATION_FAILED`,
`CONNECTION_FAILED`, `NETWORK_ERROR`, `RATE_LIMITED`, `BROKER_UNAVAILABLE`,
`UNSUPPORTED_OPERATION`, `INVALID_REQUEST`, `CONFIGURATION_ERROR`, `ADAPTER_NOT_FOUND`,
`INTERNAL_ADAPTER_ERROR`. Messages never contain credentials/tokens; broker tracebacks are not
returned.

## Registry
`BrokerRegistry` accepts trusted adapters explicitly; duplicate `broker_id` rejected; lookups and
metadata/capability discovery. No dynamic import/zips/marketplace. Built-ins (`simulated`,
`zerodha`) are registered at startup.

## Simulated broker
Connection-state and contract simulation only: `test_connection` returns a **simulated** success
(`real=False`). It implements no orders, positions, P&L, or market data; those operations raise
unsupported.

## Zerodha adapter skeleton
Metadata + capability declaration + credential schema + error mapping structure. `test_connection`
and every operational method raise `UNSUPPORTED_OPERATION`. **No network calls, no auth, no
kiteconnect import.** It never reports a real connection.

## Connection model
`BrokerConnection`: UUID, `user`, `broker_id`, `display_name`, `status`, `credential_status`,
`credentials_enc` (encrypted), `credential_hint` (masked), `last_validated_at`, `metadata`, timestamps.
Credentials are never stored in plaintext and never serialized.

## Connection lifecycle
```
CONFIGURED → VALIDATION_PENDING → VALIDATED
   ↕                ↓                 ↕
DISCONNECTED      ERROR            DISABLED
```
Transitions are validated server-side. `credential_status`: `UNVALIDATED`, `FORMAT_VALID`,
`FORMAT_INVALID`, `SIMULATED_VALIDATED`, `REAL_VALIDATED`, `ERROR`.
**Semantics:** `VALIDATED` in Phase 6 is reached only via the simulated adapter (simulated
validation). Zerodha validation is format-only and leaves the connection `CONFIGURED` with
`credential_status=FORMAT_VALID`. `VALIDATED` never implies a live authenticated broker account in
this phase.

## Credential encryption
- Algorithm: **Fernet** (AES-128-CBC + HMAC-SHA256, authenticated).
- Key: `BROKER_ENCRYPTION_KEY` from environment/secret manager; never in source.
- Production settings require a valid Fernet key (startup fails otherwise).
- Encryption/decryption centralized in `apps/brokers/crypto.py`; credentials never logged, never
  returned, never exposed to plugins/StrategyContext.
- **Key rotation:** decrypt with old key and re-encrypt with new during a controlled migration; both
  keys temporarily available. Documented in `docs/security/phase_6_broker_threat_model.md`.
- **Key backup:** store in the secret manager; losing it makes credentials undecryptable (users
  re-enter). **Compromise:** rotate key + re-encrypt + force re-auth; revoke broker sessions.
- **Deletion:** row deletion removes the ciphertext; backups retain until expiry.
- **Dev vs prod:** dev may supply a key via `.env` (`manage.py generate_broker_key`); production
  requires an external secret.

## API endpoints (authenticated; user-scoped)
| Method | Path |
|---|---|
| GET | `/api/v1/brokers/` |
| GET | `/api/v1/brokers/<broker_id>/` |
| GET/POST | `/api/v1/broker-connections/` |
| GET/PATCH/DELETE | `/api/v1/broker-connections/<uuid>/` |
| POST | `/api/v1/broker-connections/<uuid>/validate/` |
| POST | `/api/v1/broker-connections/<uuid>/disconnect/` |
| POST | `/api/v1/broker-connections/<uuid>/disable/` |
| POST | `/api/v1/broker-connections/<uuid>/enable/` |

Object-level ownership enforced (foreign connection → 404). No credentials in responses.

## Plugin / StrategyContext boundary
`StrategyContext.broker` remains a `None` Protocol stub. Future strategies will request mediated
broker operations through the platform (entitlement + risk + execution authority), never receiving
credentials or a direct SDK. Not implemented in Phase 6.

## Frontend
`BrokersPage` (real API): adapter catalogue with simulated/skeleton and capability flags (real auth,
market data off, orders off); connection list with status and masked hint; create (dynamic credential
fields), validate, disconnect/disable/enable, delete; loading/error/empty states. No fake balances or
market data.

## Explicitly not implemented
Live trading, orders, modification/cancellation, market data/streaming, positions/holdings/funds,
real broker login, real Zerodha calls, strategy execution/integration.
