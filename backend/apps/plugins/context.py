"""StrategyContext: the explicit, controlled surface a plugin may use.

Future capabilities are represented as Protocol interfaces and default to
``None``; Phase 5 only implements the clock, logger and entitlement checker.
Plugins never receive Django models, the ORM session, request objects, broker
credentials or environment variables through this context.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping, Protocol, runtime_checkable

from django.utils import timezone


@runtime_checkable
class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return timezone.now()


@runtime_checkable
class EntitlementChecker(Protocol):
    def is_entitled(self, user_id: int, strategy_slug: str) -> bool: ...


class PlatformEntitlementChecker:
    """Read-only adapter over the Phase 4 central entitlement service."""

    def is_entitled(self, user_id: int, strategy_slug: str) -> bool:
        if not user_id:
            return False
        # Imported lazily to avoid import cycles / DB access at app startup.
        from django.contrib.auth import get_user_model

        from apps.subscriptions import entitlements

        user = get_user_model().objects.filter(pk=user_id).first()
        if user is None:
            return False
        return entitlements.is_entitled(user, strategy_slug)


# --- Future interfaces (not implemented in Phase 5) -------------------------
class MarketDataProvider(Protocol):
    """Future market-data interface. Intentionally unimplemented."""


class BrokerGateway(Protocol):
    """Future mediated broker interface. INTENTIONALLY unimplemented.

    Strategies will request broker operations through the platform, which
    enforces entitlement, risk and execution safeguards. The context never
    exposes credentials or a direct broker SDK; this stub is ``None`` in Phase 6.
    """


class RiskService(Protocol):
    """Future centralized risk interface. Intentionally unimplemented."""


class ExecutionService(Protocol):
    """Future execution interface. Intentionally unimplemented."""


class NotificationService(Protocol):
    """Future notification interface. Intentionally unimplemented."""


class StateStore(Protocol):
    """Future per-instance state persistence interface. Intentionally unimplemented."""


@dataclass(frozen=True)
class StrategyContext:
    strategy_id: str
    strategy_slug: str
    instance_id: str | None = None
    user_id: int | None = None
    config: Mapping[str, Any] = field(default_factory=dict)
    clock: Clock = field(default_factory=SystemClock)
    logger: logging.Logger = field(
        default_factory=lambda: logging.getLogger("apps.plugins.strategy")
    )
    entitlements: EntitlementChecker | None = None
    market_data: MarketDataProvider | None = None
    broker: BrokerGateway | None = None
    risk: RiskService | None = None
    execution: ExecutionService | None = None
    notifications: NotificationService | None = None
    state: StateStore | None = None


def build_context(
    metadata,
    *,
    user_id: int | None = None,
    instance_id: str | None = None,
    config: Mapping[str, Any] | None = None,
) -> StrategyContext:
    return StrategyContext(
        strategy_id=metadata.plugin_id,
        strategy_slug=metadata.strategy_slug,
        instance_id=instance_id,
        user_id=user_id,
        config=dict(config or {}),
        logger=logging.getLogger(f"apps.plugins.{metadata.plugin_id}"),
        entitlements=PlatformEntitlementChecker(),
    )
