"""Standardized broker error taxonomy.

Adapters map their internal failures to these. Messages must never contain
credentials, tokens, or broker SDK tracebacks.
"""
from __future__ import annotations


class BrokerError(Exception):
    code = "BROKER_ERROR"
    default_message = "A broker error occurred."

    def __init__(self, message: str | None = None):
        self.safe_message = (message or self.default_message).strip()
        super().__init__(self.safe_message)


class BrokerAuthenticationError(BrokerError):
    code = "AUTHENTICATION_FAILED"
    default_message = "Broker authentication failed."


class BrokerCredentialError(BrokerError):
    code = "CREDENTIAL_VALIDATION_FAILED"
    default_message = "Broker credentials are invalid."


class BrokerConnectionError(BrokerError):
    code = "CONNECTION_FAILED"
    default_message = "Could not connect to the broker."


class BrokerNetworkError(BrokerError):
    code = "NETWORK_ERROR"
    default_message = "A network error occurred while contacting the broker."


class BrokerRateLimitError(BrokerError):
    code = "RATE_LIMITED"
    default_message = "The broker rate limit was exceeded."


class BrokerUnavailableError(BrokerError):
    code = "BROKER_UNAVAILABLE"
    default_message = "The broker is currently unavailable."


class BrokerUnsupportedOperationError(BrokerError):
    code = "UNSUPPORTED_OPERATION"
    default_message = "This operation is not supported by the broker adapter."


class BrokerInvalidRequestError(BrokerError):
    code = "INVALID_REQUEST"
    default_message = "The broker request is invalid."


class BrokerConfigurationError(BrokerError):
    code = "CONFIGURATION_ERROR"
    default_message = "The broker adapter is misconfigured."


class BrokerAdapterNotFoundError(BrokerError):
    code = "ADAPTER_NOT_FOUND"
    default_message = "No broker adapter is registered for this identifier."


class BrokerAdapterError(BrokerError):
    code = "INTERNAL_ADAPTER_ERROR"
    default_message = "The broker adapter encountered an internal error."
