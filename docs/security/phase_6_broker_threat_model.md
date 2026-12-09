# Phase 6 — Broker Threat Model & Credential Security

**Not a VAPT assessment.**

## Assets
Broker credentials (API keys/secrets/tokens), encrypted credential blobs, encryption key, connection
metadata, user ownership associations.

## Trust boundaries / threats / mitigations
| Threat | Mitigation |
|---|---|
| Credential theft via API | Never serialized; only masked hint returned |
| Credential theft at rest (DB dump) | Fernet encryption; key stored separately |
| Credential exposure in logs/errors | Services/logs never log values; validation errors sanitized (no instance echo) |
| Weak/missing encryption key | Production requires valid Fernet key; placeholders rejected; runtime key errors |
| Cross-user access (IDOR/BOLA) | Owner-scoped queries + object-level helper → 404 |
| Unauthorized modification/deletion | Ownership + authenticated endpoints |
| Accidental live trading | Enabled capabilities restricted to connect/validate; order/market stubs raise unsupported; Zerodha no network |
| Malicious/unsupported adapter | Trusted explicit registration only; duplicate detection; metadata validation |
| Broker SDK coupling | Only adapters may know brokers; no SDK imported in Phase 6 |
| Secret leakage to plugins | StrategyContext exposes no credentials/broker SDK |

## Encryption
- Fernet (AES-128-CBC + HMAC-SHA256) via `cryptography`.
- Key source: `BROKER_ENCRYPTION_KEY` env/secret manager; production validates it at startup.
- Key rotation: dual-key decrypt/re-encrypt migration; then remove old key.
- Backup: secret manager; loss requires credential re-entry.
- Compromise: rotate key, re-encrypt, revoke broker sessions, force re-auth.
- Deletion: row delete removes ciphertext; backups retain until retention expiry.
- Limitation: if the key is stored in the same environment as the app, a full host compromise can
  access both. External KMS/HSM is recommended for production.

## Validation-error sanitization
jsonschema messages can echo invalid values (e.g. `'short' is too short`). Broker credential errors
are rewritten to field-path + constraint only, so secret values never appear in API responses or logs.

## Residual risks
- Same-process adapters are trusted code (no sandbox).
- No KMS/HSM integration; key in environment (documented limitation).
- No per-user credential access auditing yet (logger-based).
- No broker session revocation because no real sessions exist.
- Linux/Docker/CI not validated in this phase.
