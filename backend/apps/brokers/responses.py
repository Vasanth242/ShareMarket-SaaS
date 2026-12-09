"""Broker-independent response models.

Future financial models (orders/positions/holdings/funds) are minimal stubs marked
unimplemented. Financial values use Decimal when they eventually exist.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class CredentialStructureResult:
    valid: bool
    errors: tuple[str, ...] = ()
    masked_hint: str = ""


@dataclass(frozen=True)
class ConnectionTestResult:
    ok: bool
    simulated: bool
    real: bool
    status: str
    message: str = ""


@dataclass(frozen=True)
class BrokerHealth:
    status: str  # OK | DEGRADED | FAIL | UNKNOWN
    message: str = ""


@dataclass(frozen=True)
class OperationResult:
    ok: bool
    code: str = "OK"
    message: str = ""


# --- Future contracts (NOT implemented in Phase 6) --------------------------
@dataclass(frozen=True)
class FutureQuote:
    IMPLEMENTED = False
    symbol: str
    price: Decimal | None = None


@dataclass(frozen=True)
class FutureOrder:
    IMPLEMENTED = False
    symbol: str
    quantity: Decimal
    price: Decimal | None = None


@dataclass(frozen=True)
class FuturePosition:
    IMPLEMENTED = False
    symbol: str
    quantity: Decimal


@dataclass(frozen=True)
class FutureHolding:
    IMPLEMENTED = False
    symbol: str
    quantity: Decimal


@dataclass(frozen=True)
class FutureFunds:
    IMPLEMENTED = False
    currency: str = "INR"
    available: Decimal | None = None


@dataclass(frozen=True)
class FutureAccountInfo:
    IMPLEMENTED = False
    broker_id: str
    masked_account_id: str = ""
