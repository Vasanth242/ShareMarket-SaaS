# Configuration

All configuration via environment variables (12-factor). Never commit secrets. Provide `.env.example`
(no real values).

## Core settings
| Variable | Purpose | Default |
|---|---|---|
| `DJANGO_SECRET_KEY` | Django secret | required |
| `DEBUG` | Debug mode | `false` |
| `ALLOWED_HOSTS` | Host allowlist | required |
| `DATABASE_URL` | DB connection (sqlite/postgres) | sqlite path |
| `DATA_DIR` | portable data root | `<BASE_DIR>/data` |
| `LOG_DIR` | log directory | `<BASE_DIR>/logs` |
| `ENCRYPTION_KEY` | Fernet key for broker creds (separate from DB) | required in prod |
| `LIVE_TRADING_ENABLED` | master live switch | **false** |
| `REDIS_URL` | Celery broker | `redis://localhost:6379/0` |
| `CELERY_POOL` | threads (Win) / prefork (Linux) | per-OS |
| `ACCESS_TOKEN_MINUTES` | access TTL | 15 |
| `REFRESH_TOKEN_DAYS` | refresh TTL | 7 |
| `CORS_ALLOWED_ORIGINS` | allowed SPA origins | required |
| `TIMEZONE` | trading tz | market tz |
| `RATE_LIMIT_*` | throttle settings | conservative |
| `REGISTRATION_ENABLED` | allow self-registration | true |
| `REFRESH_COOKIE_NAME` | refresh cookie name | cc_refresh |
| `REFRESH_COOKIE_SECURE` | Secure flag (prod forced) | false (true in prod) |
| `BROKER_ENCRYPTION_KEY` | Fernet key for broker credentials (prod required) | none |

## Security-sensitive
- `ENCRYPTION_KEY` generated with `Fernet.generate_key()`; stored in secret manager/env; rotate with
  re-encryption procedure.
- `LIVE_TRADING_ENABLED` must be false outside an explicitly authorized production. Setting it true
  is **necessary but not sufficient** — per-user `LiveTradingAuthorization` is also required.
- Never put secrets in the repo, frontend bundle, or logs.

## Environment separation
`development`, `testing`, `production` settings modules; production forces `DEBUG=false`, secure
cookies, HSTS, restricted CORS.
