"""Broker connection lifecycle service (no network, no trading)."""
from __future__ import annotations

from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from . import crypto
from .contracts import BrokerClient
from .errors import (
    BrokerAdapterNotFoundError,
    BrokerConnectionError,
    BrokerCredentialError,
    BrokerInvalidRequestError,
    BrokerUnsupportedOperationError,
)
from .models import BrokerConnection
from .registry import get_broker_registry

Status = BrokerConnection.Status
CredentialStatus = BrokerConnection.CredentialStatus

_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    Status.CONFIGURED: {
        Status.VALIDATION_PENDING,
        Status.DISCONNECTED,
        Status.DISABLED,
        Status.ERROR,
    },
    Status.VALIDATION_PENDING: {
        Status.VALIDATED,
        Status.CONFIGURED,
        Status.ERROR,
        Status.DISABLED,
    },
    Status.VALIDATED: {
        Status.DISCONNECTED,
        Status.DISABLED,
        Status.CONFIGURED,
        Status.ERROR,
    },
    Status.DISCONNECTED: {Status.CONFIGURED, Status.DISABLED},
    Status.DISABLED: {Status.CONFIGURED},
    Status.ERROR: {Status.CONFIGURED, Status.DISABLED, Status.DISCONNECTED},
}


@dataclass(frozen=True)
class ValidationOutcome:
    performed: bool
    simulated: bool
    real_implemented: bool
    status: str
    message: str


def _adapter(broker_id: str) -> BrokerClient:
    return get_broker_registry().get(broker_id)


def _transition(connection: BrokerConnection, target: str) -> None:
    if connection.status == target:
        return
    if target not in _ALLOWED_TRANSITIONS.get(connection.status, set()):
        raise BrokerInvalidRequestError(
            f"Cannot move connection from {connection.status} to {target}."
        )


def _validate_structure(adapter: BrokerClient, credentials) -> "crypto_result":
    result = adapter.validate_credentials_structure(credentials or {})
    if not result.valid:
        # Errors contain field paths/messages only, never values.
        raise BrokerCredentialError(
            "Credential structure is invalid: " + "; ".join(result.errors)
        )
    return result


@transaction.atomic
def create_connection(
    *,
    user,
    broker_id: str,
    display_name: str = "",
    credentials: dict,
    metadata: dict | None = None,
) -> BrokerConnection:
    adapter = _adapter(broker_id)
    result = _validate_structure(adapter, credentials)
    encrypted = crypto.encrypt_credentials(dict(credentials))
    return BrokerConnection.objects.create(
        user=user,
        broker_id=broker_id,
        display_name=(display_name or adapter.metadata.name)[:100],
        status=Status.CONFIGURED,
        credential_status=CredentialStatus.FORMAT_VALID,
        credentials_enc=encrypted,
        credential_hint=result.masked_hint,
        metadata=metadata or {},
    )


@transaction.atomic
def update_connection(
    connection: BrokerConnection,
    *,
    display_name: str | None = None,
    credentials: dict | None = None,
    metadata: dict | None = None,
) -> BrokerConnection:
    if display_name is not None:
        connection.display_name = display_name[:100]
    if metadata is not None:
        connection.metadata = metadata
    if credentials is not None:
        adapter = _adapter(connection.broker_id)
        result = _validate_structure(adapter, credentials)
        connection.credentials_enc = crypto.encrypt_credentials(dict(credentials))
        connection.credential_hint = result.masked_hint
        connection.credential_status = CredentialStatus.FORMAT_VALID
        connection.last_validated_at = None
        connection.status = Status.CONFIGURED
    connection.save()
    return connection


@transaction.atomic
def validate_connection(connection: BrokerConnection) -> ValidationOutcome:
    adapter = _adapter(connection.broker_id)
    _transition(connection, Status.VALIDATION_PENDING)
    connection.status = Status.VALIDATION_PENDING
    connection.save(update_fields=["status", "updated_at"])

    credentials = crypto.decrypt_credentials(connection.credentials_enc)

    try:
        result = adapter.test_connection(credentials)
    except BrokerUnsupportedOperationError:
        connection.status = Status.CONFIGURED
        connection.credential_status = CredentialStatus.FORMAT_VALID
        connection.save(update_fields=["status", "credential_status", "updated_at"])
        return ValidationOutcome(
            performed=False,
            simulated=False,
            real_implemented=False,
            status="NOT_IMPLEMENTED",
            message=(
                "Real broker validation is not implemented for this adapter. "
                "Only credential structure was validated."
            ),
        )

    if not result.ok:
        connection.status = Status.ERROR
        connection.credential_status = CredentialStatus.ERROR
        connection.save(update_fields=["status", "credential_status", "updated_at"])
        raise BrokerConnectionError(result.message or "Connection validation failed.")

    connection.status = Status.VALIDATED
    connection.credential_status = (
        CredentialStatus.SIMULATED_VALIDATED
        if result.simulated
        else CredentialStatus.REAL_VALIDATED
    )
    connection.last_validated_at = timezone.now()
    connection.save(
        update_fields=[
            "status",
            "credential_status",
            "last_validated_at",
            "updated_at",
        ]
    )
    return ValidationOutcome(
        performed=True,
        simulated=result.simulated,
        real_implemented=result.real,
        status=result.status,
        message=result.message,
    )


@transaction.atomic
def disconnect_connection(connection: BrokerConnection) -> BrokerConnection:
    _transition(connection, Status.DISCONNECTED)
    connection.status = Status.DISCONNECTED
    connection.save(update_fields=["status", "updated_at"])
    return connection


@transaction.atomic
def disable_connection(connection: BrokerConnection) -> BrokerConnection:
    _transition(connection, Status.DISABLED)
    connection.status = Status.DISABLED
    connection.save(update_fields=["status", "updated_at"])
    return connection


@transaction.atomic
def enable_connection(connection: BrokerConnection) -> BrokerConnection:
    _transition(connection, Status.CONFIGURED)
    connection.status = Status.CONFIGURED
    connection.save(update_fields=["status", "updated_at"])
    return connection


@transaction.atomic
def delete_connection(connection: BrokerConnection) -> None:
    connection.delete()
