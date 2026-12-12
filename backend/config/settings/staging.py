"""Staging settings: production-like, explicit secrets/hosts via environment."""
from .production import *  # noqa: F401,F403

ENVIRONMENT = "staging"
DEBUG = False

# Keep the production security and secret checks. Staging must provide:
# DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS, BROKER_ENCRYPTION_KEY and
# CSRF_TRUSTED_ORIGINS through its protected environment file.
