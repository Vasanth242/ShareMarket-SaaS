"""Base settings shared by all environments."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from apps.core.env import (
    get_bool,
    get_int,
    get_list,
    get_str,
    load_dotenv,
)
from apps.core.logging_config import build_logging

# backend/
BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

# --- Core -------------------------------------------------------------------
SECRET_KEY = get_str("DJANGO_SECRET_KEY", "insecure-development-key-change-me")
DEBUG = get_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = get_list("DJANGO_ALLOWED_HOSTS", ["localhost", "127.0.0.1"])

# --- Portable paths ---------------------------------------------------------
DATA_DIR = Path(get_str("DATA_DIR", str(BASE_DIR / "data"))).expanduser().resolve()
LOG_DIR = Path(get_str("LOG_DIR", str(BASE_DIR / "logs"))).expanduser().resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# --- Applications -----------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "corsheaders",
    "rest_framework_simplejwt.token_blacklist",
    # Platform apps
    "apps.core",
    "apps.jobs",
    "apps.strategy_runtime",
    "apps.accounts",
    "apps.permissions",
    "apps.catalog",
    "apps.subscriptions",
    "apps.plugins",
    "apps.brokers",
    "apps.audit",
    "apps.notifications",
    "apps.marketdata",
    "apps.risk",
    "apps.instances",
    "apps.execution",
    "apps.strategy_st",
    "apps.strategy_index",
    "apps.strategy_index_st",
    "apps.index_paper",
    "apps.portfolio",
    "apps.integration",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.RequestIDMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Database ---------------------------------------------------------------
# SQLite (WAL enabled on connect in apps.core.apps). Portable, migration-friendly.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(DATA_DIR / "db.sqlite3"),
        "OPTIONS": {"timeout": 20},
    }
}

# --- Auth (Django built-ins; full auth/RBAC arrives in Phase 3) -------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- i18n / tz --------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = get_str("DJANGO_TIME_ZONE", "Asia/Kolkata")
USE_I18N = True
USE_TZ = True

# --- Static files -----------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = DATA_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- DRF --------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication"
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"]
    + (["rest_framework.renderers.BrowsableAPIRenderer"] if DEBUG else []),
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.URLPathVersioning",
    "DEFAULT_VERSION": "v1",
    "ALLOWED_VERSIONS": ["v1"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/min",
        "user": "3000/hour",
        "login": "10/min",
        "register": "20/hour",
        "integration_commands": "30/min",
    },
}

# --- Authentication / JWT ---------------------------------------------------
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=get_int("ACCESS_TOKEN_MINUTES", 15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=get_int("REFRESH_TOKEN_DAYS", 7)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

REFRESH_COOKIE_NAME = get_str("REFRESH_COOKIE_NAME", "cc_refresh")
REFRESH_COOKIE_PATH = "/api/v1/auth/"
# Secure cookies are enabled in production only (see production settings).
REFRESH_COOKIE_SECURE = get_bool("REFRESH_COOKIE_SECURE", False)
REGISTRATION_ENABLED = get_bool("REGISTRATION_ENABLED", True)

# --- External ST integration (Phase 14D; read-only) --------------------------
# Directory published by the standalone adapter. Never the ST source directory.
ST_INTEGRATION_SPOOL_DIR = get_str("ST_INTEGRATION_SPOOL_DIR", "/var/lib/st-integration")

# --- ST Daily Touch operational database (read-only snapshot only) -----------
# The original file is owned and written by ST. ShareMarket never opens it for
# reads at request time: a host-side command copies it via SQLite's backup API
# into ST_LOCK_SNAPSHOT_DIR, and the API reads only that snapshot.
ST_LOCK_DB_PATH = get_str(
    "ST_LOCK_DB_PATH",
    "/home/trader/STdailytouchzerodha/daily_entry_lock.sqlite3",
)
ST_LOCK_SNAPSHOT_DIR = get_str(
    "ST_LOCK_SNAPSHOT_DIR", str(DATA_DIR / "st_lock_snapshots")
)

# --- ST telemetry spool (Phase 2; read-only ingestion) ---------------------
ST_TELEMETRY_DIR = get_str(
    "ST_TELEMETRY_DIR", "/home/trader/sharemarket-staging/data/st-telemetry"
)
INDEX_PAPER_TELEMETRY_DIR = get_str(
    "INDEX_PAPER_TELEMETRY_DIR", "/var/lib/index-paper/telemetry"
)
INDEX_PAPER_NOTIFICATIONS_ENABLED = get_bool(
    "INDEX_PAPER_NOTIFICATIONS_ENABLED", False
)
ST_NOTIFICATIONS_ENABLED = get_bool("ST_NOTIFICATIONS_ENABLED", False)
ST_OWNER_EMAIL = get_str("ST_OWNER_EMAIL", "")
LEGACY_INDEX_AVG_ENABLED = get_bool("LEGACY_INDEX_AVG_ENABLED", False)
INDEX_ST_ENABLED = get_bool("INDEX_ST_ENABLED", True)
INDEX_ST_TELEMETRY_DIR = get_str(
    "INDEX_ST_TELEMETRY_DIR", "/var/lib/index-st/telemetry"
)
INDEX_ST_NOTIFICATIONS_ENABLED = get_bool(
    "INDEX_ST_NOTIFICATIONS_ENABLED", False
)
INDEX_ST_OWNER_EMAIL = get_str("INDEX_ST_OWNER_EMAIL", "")
INDEX_ST_SOURCE_DIR = get_str("INDEX_ST_SOURCE_DIR", "/opt/index-st")
INDEX_ST_RUNTIME_VERSION = get_str("INDEX_ST_RUNTIME_VERSION", "V3.4")
INDEX_ST_RUNTIME_DB = get_str(
    "INDEX_ST_RUNTIME_DB", "/var/lib/st-v34/v34.sqlite3"
)
INDEX_ST_RUNTIME_READ_LIMIT = get_int("INDEX_ST_RUNTIME_READ_LIMIT", 200)
INDEX_ST_RUNTIME_HEALTH_LIMIT = get_int("INDEX_ST_RUNTIME_HEALTH_LIMIT", 50)
INDEX_ST_CONFIG_FILE = get_str("INDEX_ST_CONFIG_FILE", "/etc/index-st/config.json")
MARKETDATA_STATE_FILE = get_str(
    "MARKETDATA_STATE_FILE", "/var/lib/sharemarket-marketdata/latest.json"
)
INDEX_PAPER_RUNNER_COMMAND = get_str("INDEX_PAPER_RUNNER_COMMAND", "")
INDEX_PAPER_RUNNER_CWD = get_str("INDEX_PAPER_RUNNER_CWD", "")
INDEX_AVG_SOURCE_DIR = get_str("INDEX_AVG_SOURCE_DIR", "")
INDEX_AVG_CONFIG = get_str("INDEX_AVG_CONFIG", "config.json")
INDEX_AVG_DB = get_str("INDEX_AVG_DB", "data/trading.db")
INDEX_AVG_TELEMETRY = get_str(
    "INDEX_AVG_TELEMETRY", "data/index-paper-telemetry.jsonl"
)
INDEX_AVG_RUNTIME_STATUS = get_str(
    "INDEX_AVG_RUNTIME_STATUS", "data/index-avg-runtime.json"
)
INDEX_AVG_CONTROL_DIR = get_str("INDEX_AVG_CONTROL_DIR", "data/index-avg-control")
INDEX_AVG_PYTHON = get_str("INDEX_AVG_PYTHON", "")
INDEX_AVG_RUNNER_CWD = get_str("INDEX_AVG_RUNNER_CWD", "")
INDEX_AVG_DETERMINISTIC_REPLAY = get_bool("INDEX_AVG_DETERMINISTIC_REPLAY", False)
INDEX_AVG_SHUTDOWN_TIMEOUT = get_int("INDEX_AVG_SHUTDOWN_TIMEOUT", 10)
INDEX_AVG_MANAGED_BY_SYSTEMD = get_bool("INDEX_AVG_MANAGED_BY_SYSTEMD", False)
INDEX_PAPER_OWNER_EMAIL = get_str("INDEX_PAPER_OWNER_EMAIL", "")
INDEX_PAPER_FEED_SOCKET = get_str(
    "INDEX_PAPER_FEED_SOCKET", "/run/index-paper/feed.sock"
)

# --- Notifications (external delivery; disabled by default) -----------------
TELEGRAM_BOT_TOKEN = get_str("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = get_str("TELEGRAM_CHAT_ID", "")
TELEGRAM_NOTIFICATIONS_ENABLED = get_bool("TELEGRAM_NOTIFICATIONS_ENABLED", False)
TELEGRAM_CONNECT_TIMEOUT = get_int("TELEGRAM_CONNECT_TIMEOUT", 3)
TELEGRAM_READ_TIMEOUT = get_int("TELEGRAM_READ_TIMEOUT", 7)
TELEGRAM_TOTAL_TIMEOUT = get_int("TELEGRAM_TOTAL_TIMEOUT", 10)

# --- Broker credential encryption (Phase 6) ---------------------------------
# Fernet key; must be supplied via environment/secret manager in real use.
BROKER_ENCRYPTION_KEY = get_str("BROKER_ENCRYPTION_KEY", "")

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "trading-platform-cache",
    }
}

# --- Background processing --------------------------------------------------
# "null" (default): deferred. "inline": synchronous (tests/dev only).
BACKGROUND_TASK_BACKEND = get_str("BACKGROUND_TASK_BACKEND", "null")

# --- CORS -------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = get_list(
    "CORS_ALLOWED_ORIGINS",
    ["http://localhost:5173", "http://localhost:5174"],
)
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    "accept",
    "authorization",
    "content-type",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
    "x-request-id",
]

# --- Security (baseline; production overrides) ------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
# The SPA reads the CSRF cookie value to send it as X-CSRFToken on refresh/logout.
CSRF_COOKIE_HTTPONLY = False

# --- Logging ----------------------------------------------------------------
LOG_JSON = get_bool("LOG_JSON", not DEBUG)
LOGGING = build_logging(LOG_DIR, DEBUG, LOG_JSON)
