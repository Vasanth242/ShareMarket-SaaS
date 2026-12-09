"""Central entitlement service.

Future modules (strategy configuration, instance start/stop, execution safeguards)
must call this instead of implementing their own access checks. Validity is always
computed from effective dates and subscription state, so it is correct even if a
scheduled expiry job has not run.
"""
from __future__ import annotations

from django.utils import timezone

from apps.catalog.models import Strategy

from .models import StrategyEntitlement, Subscription


class EntitlementError(Exception):
    """Raised when a caller asserts an entitlement the user does not have."""


# Effective status values surfaced to callers.
class Status:
    ACTIVE = "ACTIVE"
    PENDING = "PENDING"
    SUSPENDED = "SUSPENDED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    UNAVAILABLE = "UNAVAILABLE"
    NONE = "NONE"


def _resolve_strategy(strategy) -> Strategy | None:
    if isinstance(strategy, Strategy):
        return strategy
    if strategy is None:
        return None
    return Strategy.objects.filter(slug=str(strategy)).first()


def compute_status(ent: StrategyEntitlement, at=None) -> str:
    now = at or timezone.now()
    sub = ent.subscription

    if sub.status == Subscription.Status.CANCELLED or (
        ent.status == StrategyEntitlement.Status.REVOKED
    ):
        return Status.REVOKED
    if sub.status == Subscription.Status.SUSPENDED or (
        ent.status == StrategyEntitlement.Status.SUSPENDED
    ):
        return Status.SUSPENDED
    if now >= ent.effective_until or now >= sub.expires_at:
        return Status.EXPIRED
    if now < ent.effective_from or now < sub.start_at:
        return Status.PENDING
    if not ent.strategy.is_available:
        return Status.UNAVAILABLE
    return Status.ACTIVE


def get_entitlement(user, strategy) -> StrategyEntitlement | None:
    if not getattr(user, "is_authenticated", False):
        return None
    strat = _resolve_strategy(strategy)
    if strat is None:
        return None
    candidates = list(
        StrategyEntitlement.objects.filter(user=user, strategy=strat)
        .select_related("subscription", "strategy")
        .order_by("-effective_until")
    )
    for ent in candidates:
        if compute_status(ent) == Status.ACTIVE:
            return ent
    return candidates[0] if candidates else None


def is_entitled(user, strategy) -> bool:
    ent = get_entitlement(user, strategy)
    return bool(ent and compute_status(ent) == Status.ACTIVE)


def get_entitlement_status(user, strategy) -> dict:
    strat = _resolve_strategy(strategy)
    ent = get_entitlement(user, strategy)
    if ent is None:
        return {
            "entitled": False,
            "status": Status.NONE,
            "strategy": getattr(strat, "slug", None),
            "effective_from": None,
            "effective_until": None,
        }
    status = compute_status(ent)
    return {
        "entitled": status == Status.ACTIVE,
        "status": status,
        "strategy": ent.strategy.slug,
        "effective_from": ent.effective_from,
        "effective_until": ent.effective_until,
        "subscription_id": str(ent.subscription_id),
    }


def assert_entitled(user, strategy) -> None:
    if not is_entitled(user, strategy):
        raise EntitlementError("User is not entitled to this strategy.")


def list_entitlements(user):
    if not getattr(user, "is_authenticated", False):
        return StrategyEntitlement.objects.none()
    return (
        StrategyEntitlement.objects.filter(user=user)
        .select_related("strategy", "subscription")
        .order_by("-effective_until")
    )
