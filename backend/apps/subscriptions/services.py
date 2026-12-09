"""Subscription lifecycle service.

All status changes go through here to enforce valid transitions and keep
entitlements in sync. Operations are transactional.
"""
from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Strategy

from .models import StrategyEntitlement, Subscription, SubscriptionPlan


class SubscriptionError(ValueError):
    """Raised for invalid subscription operations (mapped to HTTP 400)."""


ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    Subscription.Status.PENDING: {
        Subscription.Status.ACTIVE,
        Subscription.Status.CANCELLED,
    },
    Subscription.Status.ACTIVE: {
        Subscription.Status.SUSPENDED,
        Subscription.Status.CANCELLED,
        Subscription.Status.EXPIRED,
    },
    Subscription.Status.SUSPENDED: {
        Subscription.Status.ACTIVE,
        Subscription.Status.CANCELLED,
        Subscription.Status.EXPIRED,
    },
    Subscription.Status.EXPIRED: {Subscription.Status.ACTIVE},
    Subscription.Status.CANCELLED: set(),
}


def _ensure_transition(sub: Subscription, target: str) -> None:
    if sub.status == target:
        return
    if target not in ALLOWED_TRANSITIONS.get(sub.status, set()):
        raise SubscriptionError(
            f"Cannot transition subscription from {sub.status} to {target}."
        )


def _entitlement_status_for(sub: Subscription) -> str:
    mapping = {
        Subscription.Status.ACTIVE: StrategyEntitlement.Status.ACTIVE,
        Subscription.Status.SUSPENDED: StrategyEntitlement.Status.SUSPENDED,
        Subscription.Status.EXPIRED: StrategyEntitlement.Status.EXPIRED,
        Subscription.Status.CANCELLED: StrategyEntitlement.Status.REVOKED,
        Subscription.Status.PENDING: StrategyEntitlement.Status.SUSPENDED,
    }
    return mapping[sub.effective_status()]


def _reconcile_active_conflicts(
    user, strategies, exclude_subscription: Subscription | None = None
) -> None:
    """Downgrade stale ACTIVE entitlements and reject genuine conflicts.

    Stored entitlement status can lag behind time; this keeps the partial unique
    constraint (one ACTIVE per user+strategy) satisfiable and blocks real overlaps.
    """
    now = timezone.now()
    qs = StrategyEntitlement.objects.filter(
        user=user,
        strategy__in=list(strategies),
        status=StrategyEntitlement.Status.ACTIVE,
    ).select_related("subscription", "strategy")
    if exclude_subscription is not None:
        qs = qs.exclude(subscription=exclude_subscription)

    for ent in qs:
        sub = ent.subscription
        still_valid = (
            sub.effective_status(now) == Subscription.Status.ACTIVE
            and ent.effective_from <= now < ent.effective_until
        )
        if still_valid:
            raise SubscriptionError(
                f"User is already entitled to strategy '{ent.strategy.slug}'."
            )
        ent.status = (
            StrategyEntitlement.Status.REVOKED
            if sub.status == Subscription.Status.CANCELLED
            else StrategyEntitlement.Status.EXPIRED
        )
        ent.save(update_fields=["status", "updated_at"])


def sync_entitlements(sub: Subscription) -> None:
    """Create/update entitlements derived from the subscription's plan."""
    desired = _entitlement_status_for(sub)
    strategies = list(sub.plan.strategies.all())
    existing = {
        e.strategy_id: e
        for e in StrategyEntitlement.objects.filter(subscription=sub)
    }

    for strat in strategies:
        ent = existing.get(strat.id)
        if ent is None:
            StrategyEntitlement.objects.create(
                user=sub.user,
                strategy=strat,
                subscription=sub,
                status=desired,
                effective_from=sub.start_at,
                effective_until=sub.expires_at,
            )
        else:
            ent.user = sub.user
            ent.effective_from = sub.start_at
            ent.effective_until = sub.expires_at
            ent.status = desired
            ent.save()

    stale_ids = set(existing) - {s.id for s in strategies}
    if stale_ids:
        StrategyEntitlement.objects.filter(
            subscription=sub, strategy_id__in=stale_ids
        ).delete()


@transaction.atomic
def create_subscription(
    *,
    user,
    plan: SubscriptionPlan,
    start_at=None,
    expires_at=None,
    status: str = Subscription.Status.ACTIVE,
) -> Subscription:
    if not plan.is_enabled:
        raise SubscriptionError("This plan is not available.")
    now = timezone.now()
    start = start_at or now
    expires = expires_at or (start + timedelta(days=plan.duration_days))
    if expires <= start:
        raise SubscriptionError("Expiry must be after the start date.")

    if status == Subscription.Status.ACTIVE:
        _reconcile_active_conflicts(user, plan.strategies.all())

    sub = Subscription.objects.create(
        user=user,
        plan=plan,
        status=status,
        start_at=start,
        expires_at=expires,
    )
    sync_entitlements(sub)
    return sub


@transaction.atomic
def activate(sub: Subscription, expires_at=None) -> Subscription:
    _ensure_transition(sub, Subscription.Status.ACTIVE)
    now = timezone.now()
    if expires_at is not None:
        if expires_at <= sub.start_at:
            raise SubscriptionError("Expiry must be after the start date.")
        sub.expires_at = expires_at
    elif sub.expires_at <= now:
        sub.expires_at = now + timedelta(days=sub.plan.duration_days)

    _reconcile_active_conflicts(
        sub.user, sub.plan.strategies.all(), exclude_subscription=sub
    )
    sub.status = Subscription.Status.ACTIVE
    sub.save(update_fields=["status", "expires_at", "updated_at"])
    sync_entitlements(sub)
    return sub


@transaction.atomic
def suspend(sub: Subscription) -> Subscription:
    _ensure_transition(sub, Subscription.Status.SUSPENDED)
    sub.status = Subscription.Status.SUSPENDED
    sub.save(update_fields=["status", "updated_at"])
    sync_entitlements(sub)
    return sub


@transaction.atomic
def cancel(sub: Subscription) -> Subscription:
    _ensure_transition(sub, Subscription.Status.CANCELLED)
    sub.status = Subscription.Status.CANCELLED
    sub.save(update_fields=["status", "updated_at"])
    sync_entitlements(sub)
    return sub


@transaction.atomic
def expire(sub: Subscription) -> Subscription:
    _ensure_transition(sub, Subscription.Status.EXPIRED)
    sub.status = Subscription.Status.EXPIRED
    sub.save(update_fields=["status", "updated_at"])
    sync_entitlements(sub)
    return sub


@transaction.atomic
def renew(sub: Subscription, *, expires_at=None, extend_days=None) -> Subscription:
    if expires_at is None and extend_days is None:
        raise SubscriptionError("Provide either expires_at or extend_days.")
    now = timezone.now()
    base = max(sub.expires_at, now) if sub.expires_at else now
    new_expires = expires_at or (base + timedelta(days=int(extend_days or 0)))
    if new_expires <= sub.start_at:
        raise SubscriptionError("Expiry must be after the start date.")

    if sub.status != Subscription.Status.ACTIVE:
        _ensure_transition(sub, Subscription.Status.ACTIVE)

    _reconcile_active_conflicts(
        sub.user, sub.plan.strategies.all(), exclude_subscription=sub
    )
    sub.expires_at = new_expires
    sub.status = Subscription.Status.ACTIVE
    sub.save(update_fields=["expires_at", "status", "updated_at"])
    sync_entitlements(sub)
    return sub


def sweep_expired(now=None) -> int:
    """Housekeeping: sync stored status for time-expired subscriptions.

    Not required for correctness — the entitlement service computes validity from
    dates. Safe to run manually/periodically.
    """
    now = now or timezone.now()
    count = 0
    for sub in Subscription.objects.filter(
        status__in=[
            Subscription.Status.PENDING,
            Subscription.Status.ACTIVE,
            Subscription.Status.SUSPENDED,
        ],
        expires_at__lte=now,
    ):
        sub.status = Subscription.Status.EXPIRED
        sub.save(update_fields=["status", "updated_at"])
        sync_entitlements(sub)
        count += 1
    return count


def strategies_for_plan(plan: SubscriptionPlan):
    return Strategy.objects.filter(plans=plan)
