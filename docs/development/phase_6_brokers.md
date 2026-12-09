# Phase 6 — Broker Implementation Notes

## New backend
```
apps/brokers/
  capabilities.py errors.py responses.py credential_schema.py
  contracts.py registry.py bootstrap.py crypto.py
  adapters/simulated.py adapters/zerodha.py
  models.py services.py serializers.py views.py urls.py admin.py
  management/commands/generate_broker_key.py
  tests/
```
Dependency: `cryptography==50.0.2`.

## New frontend
```
src/services/brokers.ts
src/features/brokers/BrokersPage.tsx
```
`/brokers` is now a real page; dashboard reflects Phase 6.

## Configuration
Generate a key and set it:
```powershell
cd backend
python manage.py generate_broker_key   # prints a Fernet key
# put it in backend/.env: BROKER_ENCRYPTION_KEY=<key>
```
Production requires a valid key (startup fails otherwise). Never commit the key.

## Verification (executed, Windows)
- `manage.py check` (dev + prod skeleton): 0 issues.
- `makemigrations --check`: no changes.
- `manage.py test --settings=config.settings.testing`: **226 tests OK** (175 prior + 51 new).
- Migration: `brokers.0001` applied.
- Frontend `npm run typecheck`: 0 errors; `npm run build`: OK.
- CI not executed locally; Linux/Docker not executed.

## Notes
- Simulated adapter validates connection state only; Zerodha is a skeleton with **no network**.
- `VALIDATED` = simulated/structure validation here, never a live broker account.
- No orders, market data, positions, holdings or funds are implemented.
- StrategyContext broker interface remains a `None` stub.
