"""Production settings. Requires explicit secrets and hosts via environment."""
from cryptography.fernet import Fernet

from apps.core.env import ConfigError, get_required, get_list
from .base import *  # noqa: F401,F403

DEBUG = False

SECRET_KEY = get_required("DJANGO_SECRET_KEY")
_PLACEHOLDER_SECRETS = {
    "change-me-in-production",
    "changeme",
    "secret",
    "insecure-development-key-change-me",
}
if SECRET_KEY in _PLACEHOLDER_SECRETS or SECRET_KEY.startswith("insecure-"):
    raise ConfigError("Refusing to start production with a placeholder SECRET_KEY.")
if len(SECRET_KEY) < 32:
    raise ConfigError("DJANGO_SECRET_KEY must be at least 32 characters in production.")

ALLOWED_HOSTS = get_list("DJANGO_ALLOWED_HOSTS", [])
if not ALLOWED_HOSTS:
    raise ConfigError("DJANGO_ALLOWED_HOSTS must be set in production.")

# Broker credential encryption key: required and must be a valid Fernet key.
BROKER_ENCRYPTION_KEY = get_required("BROKER_ENCRYPTION_KEY")
try:
    Fernet(BROKER_ENCRYPTION_KEY.encode())
except (ValueError, TypeError) as exc:
    raise ConfigError(
        "BROKER_ENCRYPTION_KEY must be a valid Fernet key in production."
    ) from exc

# Transport security (assumes TLS terminated at a trusted reverse proxy).
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_REFERRER_POLICY = "same-origin"

CSRF_TRUSTED_ORIGINS = get_list("CSRF_TRUSTED_ORIGINS", [])
CORS_ALLOW_ALL_ORIGINS = False

# Refresh cookie is Secure in production.
REFRESH_COOKIE_SECURE = True

LOGGING = build_logging(LOG_DIR, debug=False, json_output=get_bool("LOG_JSON", True))  # noqa: F405
