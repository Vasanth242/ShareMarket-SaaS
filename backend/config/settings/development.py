"""Development settings. Never use for production."""
from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["*"]

# Django's Origin check for unsafe requests. The Vite dev proxy forwards the
# browser Origin (localhost:5173) while Django receives Host 127.0.0.1:8000.
# Development only; production reads CSRF_TRUSTED_ORIGINS from the environment.
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]

# Permissive CORS in development only.
CORS_ALLOW_ALL_ORIGINS = True

LOGGING = build_logging(LOG_DIR, debug=True, json_output=False)  # noqa: F405
