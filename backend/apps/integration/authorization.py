"""Ownership, declared execution mode and explicit LIVE authorization.

Rules enforced here (server-side, never trusted from the UI):
- LIVE authorization is opt-in and expires.
- Only strategies declared as supporting LIVE can be authorized.
- Index-avg is PAPER-only and cannot be authorized for LIVE.
- Only users holding ``live.authorize`` may grant or revoke.
- Every transition is audited and notified (deduplicated).
"""
from __future__ import annotations

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.catalog.models import Strategy
from apps.permissions.services import user_has_permission
from apps.notifications.services import notify_once

from .models import LiveAuthorization, StrategyExecutionMode, TradingAccount

EXTERNAL_LIVE_SLUG = "st-daily-touch"
PAPER_ONLY_SLUGS = frozenset({"index-avg"})

MAX_AUTHORIZATION_DAYS = 30
DEFAULT_AUTHORIZATION_HOURS = 8


class AuthorizationError(ValueError):
    """Invalid authorization request/transition (mapped to HTTP 400)."""


class AuthorizationDenied(PermissionError):
    """Caller lacks the permission for this transition (mapped to HTTP 403)."""


def _policy_defaults(strategy: Strategy) -> dict:
    if strategy.slug == EXTERNAL_LIVE_SLUG:
        return {
            "mode": StrategyExecutionMode.Mode.LIVE,
            "supports_live": True,
            "execution_location": StrategyExecutionMode.Location.EXTERNAL,
            "reason": "Existing external ST service; read-only integration.",
        }
    return {
        "mode": StrategyExecutionMode.Mode.PAPER,
        "supports_live": False,
        "execution_location": StrategyExecutionMode.Location.INTERNAL,
        "reason": "Paper-only strategy.",
    }


def execution_mode_for(strategy: Strategy) -> StrategyExecutionMode:
    policy, _ = StrategyExecutionMode.objects.get_or_create(
        strategy=strategy, defaults=_policy_defaults(strategy)
    )
    return policy


def strategy_is_paper_only(strategy: Strategy) -> bool:
    policy = execution_mode_for(strategy)
    return strategy.slug in PAPER_ONLY_SLUGS or not policy.supports_live


@transaction.atomic
def set_strategy_mode(
    *, strategy: Strategy, mode: str, actor, reason: str = ""
) -> StrategyExecutionMode:
    if mode not in StrategyExecutionMode.Mode.values:
        raise AuthorizationError("Unknown execution mode.")
    policy = execution_mode_for(strategy)
    if mode == StrategyExecutionMode.Mode.LIVE:
        if not policy.supports_live:
            raise AuthorizationError(
                f"Strategy '{strategy.slug}' does not support LIVE execution."
            )
        if strategy.slug in PAPER_ONLY_SLUGS:
            raise AuthorizationError(
                f"Strategy '{strategy.slug}' is PAPER-only by policy."
            )
    previous = policy.mode
    if previous != mode:
        policy.mode = mode
        policy.reason = (reason or "")[:255]
        policy.updated_by = actor
        policy.save(update_fields=["mode", "reason", "updated_by", "updated_at"])
        audit_record(
            event="integration.execution_mode.changed",
            actor=actor,
            user=actor,
            resource_type="StrategyExecutionMode",
            resource_id=str(policy.pk),
            reason=reason[:255],
            metadata={
                "strategy": strategy.slug,
                "from": previous,
                "to": mode,
            },
        )
        notify_once(
            event_type="integration.execution_mode.changed",
            dedupe_key=f"{strategy.slug}:{previous}->{mode}:{int(timezone.now().timestamp())}",
            title=f"Execution mode changed: {strategy.slug} -> {mode}",
            severity="WARN",
            user=actor,
            metadata={"strategy": strategy.slug, "from": previous, "to": mode},
        )
    return policy


# --------------------------------------------------------------------- LIVE auth


def _ensure_live_capable(strategy: Strategy) -> StrategyExecutionMode:
    policy = execution_mode_for(strategy)
    if not policy.supports_live or strategy.slug in PAPER_ONLY_SLUGS:
        raise AuthorizationError(
            f"Strategy '{strategy.slug}' cannot be authorized for LIVE execution."
        )
    return policy


@transaction.atomic
def request_live_authorization(
    *,
    user,
    strategy: Strategy,
    trading_account: TradingAccount,
    expires_at=None,
    reason: str = "",
) -> tuple[LiveAuthorization, bool]:
    _ensure_live_capable(strategy)
    if trading_account.user_id != getattr(user, "pk", None):
        raise AuthorizationError("Trading account is not owned by this user.")
    if not trading_account.is_active:
        raise AuthorizationError("Trading account is not active.")
    if trading_account.environment != TradingAccount.Environment.LIVE:
        raise AuthorizationError("Trading account is not a LIVE environment account.")
    if not trading_account.strategies.filter(pk=strategy.pk).exists():
        raise AuthorizationError("Trading account is not linked to this strategy.")

    usable = usable_authorization(user, strategy, trading_account)
    if usable is not None:
        return usable, False

    if expires_at is not None:
        _validate_expiry(expires_at)

    try:
        auth = LiveAuthorization.objects.create(
            user=user,
            strategy=strategy,
            trading_account=trading_account,
            status=LiveAuthorization.Status.PENDING,
            expires_at=expires_at,
            reason=(reason or "")[:255],
        )
    except IntegrityError as exc:  # pragma: no cover - constraint race
        raise AuthorizationError("An authorization request already exists.") from exc

    audit_record(
        event="integration.live_authorization.requested",
        actor=user,
        user=user,
        resource_type="LiveAuthorization",
        resource_id=str(auth.pk),
        reason=(reason or "")[:255],
        metadata={
            "strategy": strategy.slug,
            "account": trading_account.external_ref,
        },
    )
    return auth, True


def _validate_expiry(expires_at) -> None:
    now = timezone.now()
    if expires_at <= now:
        raise AuthorizationError("Expiry must be in the future.")
    if expires_at > now + timedelta(days=MAX_AUTHORIZATION_DAYS):
        raise AuthorizationError(
            f"Authorization cannot exceed {MAX_AUTHORIZATION_DAYS} days."
        )


def _require_authorizer(actor) -> None:
    if not user_has_permission(actor, "live.authorize"):
        raise AuthorizationDenied("Missing permission: live.authorize.")


@transaction.atomic
def grant_live_authorization(
    *, authorization: LiveAuthorization, approver, expires_at=None
) -> LiveAuthorization:
    _require_authorizer(approver)
    _ensure_live_capable(authorization.strategy)

    if authorization.status == LiveAuthorization.Status.ACTIVE:
        if authorization.is_usable():
            raise AuthorizationError("Authorization is already active.")
        authorization.status = LiveAuthorization.Status.EXPIRED

    if authorization.status not in (
        LiveAuthorization.Status.PENDING,
        LiveAuthorization.Status.EXPIRED,
    ):
        raise AuthorizationError(
            f"Cannot grant an authorization in state {authorization.status}."
        )
    if not authorization.trading_account.is_active:
        raise AuthorizationError("Trading account is not active.")
    if authorization.trading_account.environment != TradingAccount.Environment.LIVE:
        raise AuthorizationError("Trading account is not a LIVE environment account.")

    if (
        getattr(approver, "pk", None) == authorization.user_id
        and not getattr(approver, "is_superuser", False)
    ):
        raise AuthorizationDenied(
            "The requesting user cannot approve their own LIVE authorization."
        )

    expiry = expires_at or (timezone.now() + timedelta(hours=DEFAULT_AUTHORIZATION_HOURS))
    _validate_expiry(expiry)

    authorization.status = LiveAuthorization.Status.ACTIVE
    authorization.granted_by = approver
    authorization.granted_at = timezone.now()
    authorization.expires_at = expiry
    try:
        authorization.save(
            update_fields=[
                "status",
                "granted_by",
                "granted_at",
                "expires_at",
                "updated_at",
            ]
        )
    except IntegrityError as exc:
        raise AuthorizationError(
            "An active LIVE authorization already exists for this account and strategy."
        ) from exc
    audit_record(
        event="integration.live_authorization.granted",
        actor=approver,
        user=authorization.user,
        resource_type="LiveAuthorization",
        resource_id=str(authorization.pk),
        metadata={
            "strategy": authorization.strategy.slug,
            "account": authorization.trading_account.external_ref,
            "expires_at": expiry.isoformat(),
        },
    )
    notify_once(
        event_type="integration.live_authorization.granted",
        dedupe_key=str(authorization.pk),
        title=f"LIVE authorization granted for {authorization.strategy.slug}",
        severity="WARN",
        user=authorization.user,
        metadata={"authorization_id": str(authorization.pk)},
    )
    return authorization


@transaction.atomic
def revoke_live_authorization(
    *, authorization: LiveAuthorization, revoker, reason: str = ""
) -> LiveAuthorization:
    _require_authorizer(revoker)
    if authorization.status not in (
        LiveAuthorization.Status.ACTIVE,
        LiveAuthorization.Status.PENDING,
    ):
        raise AuthorizationError(
            f"Cannot revoke an authorization in state {authorization.status}."
        )
    authorization.status = LiveAuthorization.Status.REVOKED
    authorization.revoked_at = timezone.now()
    authorization.revoked_by = revoker
    authorization.reason = (reason or authorization.reason)[:255]
    authorization.save(
        update_fields=["status", "revoked_at", "revoked_by", "reason", "updated_at"]
    )
    audit_record(
        event="integration.live_authorization.revoked",
        actor=revoker,
        user=authorization.user,
        resource_type="LiveAuthorization",
        resource_id=str(authorization.pk),
        reason=(reason or "")[:255],
        metadata={"strategy": authorization.strategy.slug},
    )
    notify_once(
        event_type="integration.live_authorization.revoked",
        dedupe_key=str(authorization.pk),
        title=f"LIVE authorization revoked for {authorization.strategy.slug}",
        severity="WARN",
        user=authorization.user,
        metadata={"authorization_id": str(authorization.pk)},
    )
    return authorization


def usable_authorization(
    user, strategy: Strategy, trading_account: TradingAccount | None = None, at=None
) -> LiveAuthorization | None:
    now = at or timezone.now()
    qs = LiveAuthorization.objects.filter(
        user=user,
        strategy=strategy,
        status=LiveAuthorization.Status.ACTIVE,
        expires_at__gt=now,
    ).select_related("trading_account")
    if trading_account is not None:
        qs = qs.filter(trading_account=trading_account)
    for auth in qs:
        if auth.trading_account.is_active and (
            auth.trading_account.environment == TradingAccount.Environment.LIVE
        ):
            return auth
    return None


def has_usable_live_authorization(
    user, strategy: Strategy, trading_account: TradingAccount | None = None, at=None
) -> bool:
    return usable_authorization(user, strategy, trading_account, at) is not None
