"""Central paper-only daily-loss guardrail.

This is an execution gate, not strategy logic: it can reject new entry
instructions but never creates entries/exits or liquidates positions.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import DailyRiskSnapshot


def _portfolio_totals(user) -> tuple[Decimal, Decimal, bool]:
    from apps.portfolio import services as portfolio_services

    summary = portfolio_services.summary(user)
    return (
        Decimal(str(summary["realized_total"])),
        Decimal(str(summary["unrealized_pnl"])),
        bool(summary["priced"]),
    )


def _current_totals(user):
    try:
        return _portfolio_totals(user)
    except Exception:
        return None


def ensure_daily_snapshot(user, trade_date: date | None = None) -> DailyRiskSnapshot | None:
    """Create/reuse the first complete paper baseline for the user's IST day."""
    day = trade_date or timezone.localdate()
    totals = _current_totals(user)
    if totals is None:
        return None
    realized, unrealized, priced = totals

    with transaction.atomic():
        snapshot = (
            DailyRiskSnapshot.objects.select_for_update()
            .filter(user=user, trade_date=day)
            .first()
        )
        if snapshot is None:
            try:
                return DailyRiskSnapshot.objects.create(
                    user=user,
                    trade_date=day,
                    start_realized=realized,
                    start_unrealized=unrealized,
                    baseline_complete=priced,
                )
            except IntegrityError:
                snapshot = DailyRiskSnapshot.objects.get(user=user, trade_date=day)
        if not snapshot.baseline_complete and priced:
            snapshot.start_realized = realized
            snapshot.start_unrealized = unrealized
            snapshot.baseline_complete = True
            snapshot.save(
                update_fields=[
                    "start_realized",
                    "start_unrealized",
                    "baseline_complete",
                    "updated_at",
                ]
            )
        return snapshot


def daily_loss_status(user, trade_date: date | None = None, *, ensure: bool = True, config=None) -> dict:
    """Return the computed paper daily-loss guardrail status (no strategy decisions)."""
    from .services import get_effective_config

    day = trade_date or timezone.localdate()
    cfg = config or get_effective_config(user)
    limit = Decimal(str(cfg.max_daily_loss or 0))

    snapshot = None
    if ensure:
        snapshot = ensure_daily_snapshot(user, day)
    else:
        snapshot = DailyRiskSnapshot.objects.filter(user=user, trade_date=day).first()

    if snapshot is None:
        return {
            "trade_date": day.isoformat(),
            "status": "NOT_INITIALIZED",
            "available": False,
            "breached": False,
            "reason": "Daily baseline starts on the first paper session/risk evaluation.",
            "limit": str(limit),
            "daily_loss_enforced": True,
        }

    totals = _current_totals(user)
    if totals is None:
        return {
            "trade_date": day.isoformat(),
            "status": "UNAVAILABLE",
            "available": False,
            "breached": False,
            "reason": "Portfolio P&L could not be computed.",
            "limit": str(limit),
            "baseline_complete": snapshot.baseline_complete,
            "daily_loss_enforced": True,
        }
    realized, unrealized, priced = totals
    if not snapshot.baseline_complete or not priced:
        return {
            "trade_date": day.isoformat(),
            "status": "UNAVAILABLE",
            "available": False,
            "breached": False,
            "reason": "Baseline or open-position marks are unavailable.",
            "limit": str(limit),
            "baseline_complete": snapshot.baseline_complete,
            "daily_loss_enforced": True,
        }

    daily_pnl = (realized - snapshot.start_realized) + (
        unrealized - snapshot.start_unrealized
    )
    if limit <= 0:
        return {
            "trade_date": day.isoformat(),
            "status": "DISABLED",
            "available": True,
            "breached": False,
            "reason": "max_daily_loss <= 0 disables enforcement.",
            "limit": str(limit),
            "daily_pnl": str(daily_pnl),
            "baseline_complete": True,
            "baseline_created_at": snapshot.created_at.isoformat(),
            "start_realized": str(snapshot.start_realized),
            "start_unrealized": str(snapshot.start_unrealized),
            "realized_total": str(realized),
            "unrealized_total": str(unrealized),
            "daily_loss_enforced": True,
        }

    breached = daily_pnl <= -limit
    return {
        "trade_date": day.isoformat(),
        "status": "BREACHED" if breached else "OK",
        "available": True,
        "breached": breached,
        "reason": (
            "Daily loss limit reached." if breached else "Within daily loss limit."
        ),
        "limit": str(limit),
        "remaining": str(limit + daily_pnl),
        "daily_pnl": str(daily_pnl),
        "baseline_complete": True,
        "baseline_created_at": snapshot.created_at.isoformat(),
        "start_realized": str(snapshot.start_realized),
        "start_unrealized": str(snapshot.start_unrealized),
        "realized_total": str(realized),
        "unrealized_total": str(unrealized),
        "daily_loss_enforced": True,
    }
