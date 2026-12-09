"""Centralized credential encryption (Fernet / AES-128-CBC + HMAC).

The key comes from ``settings.BROKER_ENCRYPTION_KEY`` (environment/secret manager),
never from source. Plaintext credentials never leave this module except as returned
dicts to trusted server-side services; they are never logged or serialized.
"""
from __future__ import annotations

import json

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

from .errors import BrokerConfigurationError, BrokerCredentialError

_PLACEHOLDER_KEYS = {
    "",
    "change-me",
    "dev-key",
    "changeme",
    "insecure",
}


def _key() -> bytes:
    raw = (getattr(settings, "BROKER_ENCRYPTION_KEY", "") or "").strip()
    if raw in _PLACEHOLDER_KEYS:
        raise BrokerConfigurationError(
            "Broker encryption key is not configured. Set BROKER_ENCRYPTION_KEY."
        )
    return raw.encode()


def _fernet() -> Fernet:
    try:
        return Fernet(_key())
    except (ValueError, TypeError) as exc:
        raise BrokerConfigurationError(
            "Broker encryption key is invalid (expected a Fernet key)."
        ) from exc


def encrypt_credentials(data: dict) -> str:
    payload = json.dumps(data, separators=(",", ":"), sort_keys=True).encode()
    return _fernet().encrypt(payload).decode()


def decrypt_credentials(token: str) -> dict:
    try:
        raw = _fernet().decrypt(token.encode())
        return json.loads(raw.decode())
    except InvalidToken as exc:
        raise BrokerCredentialError(
            "Stored broker credentials could not be decrypted."
        ) from exc
    except (ValueError, json.JSONDecodeError) as exc:
        raise BrokerCredentialError(
            "Stored broker credentials are malformed."
        ) from exc
