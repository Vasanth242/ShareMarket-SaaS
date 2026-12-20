"""Testing settings: fast, isolated, never touches real data."""
import base64

from .base import *  # noqa: F401,F403

# Test-only deterministic Fernet key (never used in production).
BROKER_ENCRYPTION_KEY = base64.urlsafe_b64encode(b"0" * 32).decode()

DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
# Restrictive CORS so tests can assert allowed vs. disallowed origins.
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = ["http://localhost:5173"]
REFRESH_COOKIE_SECURE = False

DATABASES = {  # noqa: F405
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
        "OPTIONS": {"timeout": 20},
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Legacy Index-avg adapters stay registered only for historical regression tests.
# Production/staging defaults to False; their catalogue entries are unavailable.
LEGACY_INDEX_AVG_ENABLED = True

LOGGING = build_logging(LOG_DIR, debug=False, json_output=False)  # noqa: F405
