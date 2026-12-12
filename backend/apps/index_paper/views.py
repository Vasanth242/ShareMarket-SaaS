"""Read-only Index-avg PAPER APIs."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record
from apps.permissions.permissions import HasRequiredPermissions
from apps.permissions.services import user_has_permission

from . import runtime
from .ingest import IndexPaperOwnerMissing, ingest_spool
from .models import (
    IndexPaperEvent,
    IndexPaperIngestionState,
    IndexPaperManualCloseRequest,
    IndexPaperOrder,
    IndexPaperPosition,
    IndexPaperRuntimeState,
    IndexPaperTrade,
)


def _dec(value):
    return format(value, "f") if value is not None else None


def _is_platform_admin(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and (
            user.is_superuser
            or user_has_permission(user, "admin.users.manage")
        )
    )


def _scoped(qs, user):
    if _is_platform_admin(user):
        return qs
    return qs.filter(owner=user)


def _event(row):
    return {
        "event_id": row.event_id,
        "event_type": row.event_type,
        "symbol": row.symbol,
        "side": row.side,
        "status": row.status,
        "timestamp_utc": row.timestamp_utc.isoformat(),
        "trading_date": row.trading_date.isoformat() if row.trading_date else None,
        "order_id": row.order_id,
        "position_id": row.position_id,
        "provenance": row.provenance,
        "payload": row.payload,
    }


def _position(row):
    return {
        "position_id": row.position_id,
        "symbol": row.symbol,
        "side": row.side,
        "status": row.status,
        "quantity": _dec(row.quantity),
        "remaining_quantity": _dec(row.remaining_quantity),
        "entry_price": _dec(row.entry_price),
        "current_price": _dec(row.current_price),
        "stop_price": _dec(row.stop_price),
        "target1": _dec(row.target1),
        "target2": _dec(row.target2),
        "realized_pnl": _dec(row.realized_pnl),
        "unrealized_pnl": _dec(row.unrealized_pnl),
        "protection_status": row.protection_status,
        "opened_at": row.opened_at.isoformat() if row.opened_at else None,
        "closed_at": row.closed_at.isoformat() if row.closed_at else None,
        "provenance": row.provenance,
        "updated_at": row.updated_at.isoformat(),
    }


def _order(row):
    return {
        "order_id": row.order_id,
        "symbol": row.symbol,
        "side": row.side,
        "order_type": row.order_type,
        "status": row.status,
        "quantity": _dec(row.quantity),
        "filled_quantity": _dec(row.filled_quantity),
        "remaining_quantity": _dec(row.remaining_quantity),
        "price": _dec(row.price),
        "trigger_price": _dec(row.trigger_price),
        "reason": row.reason,
        "executed_at": row.executed_at.isoformat() if row.executed_at else None,
        "provenance": row.provenance,
    }


def _trade(row):
    return {
        "trade_id": row.trade_id,
        "symbol": row.symbol,
        "side": row.side,
        "quantity": _dec(row.quantity),
        "entry_price": _dec(row.entry_price),
        "exit_price": _dec(row.exit_price),
        "realized_pnl": _dec(row.realized_pnl),
        "exit_reason": row.exit_reason,
        "opened_at": row.opened_at.isoformat() if row.opened_at else None,
        "closed_at": row.closed_at.isoformat(),
        "provenance": row.provenance,
    }


class BaseView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["strategies.view"]


class OverviewView(BaseView):
    def get(self, request):
        today = timezone.localdate()
        events = _scoped(IndexPaperEvent.objects.filter(trading_date=today), request.user)
        positions = _scoped(
            IndexPaperPosition.objects.exclude(status__in=["CLOSED", "EXITED"]),
            request.user,
        )
        trades = _scoped(
            IndexPaperTrade.objects.filter(closed_at__date=today), request.user
        )
        realized = sum((r.realized_pnl for r in trades), Decimal("0"))
        unrealized = [
            r.unrealized_pnl
            for r in positions
            if r.unrealized_pnl is not None
        ]
        latest = events.order_by("-timestamp_utc").first()
        age = (
            int((timezone.now() - latest.timestamp_utc).total_seconds())
            if latest
            else None
        )
        return Response(
            {
                "trading_date": today.isoformat(),
                "events_today": events.count(),
                "signals_today": events.filter(
                    event_type__in=["SIGNAL", "ENTRY_SIGNAL"]
                ).count(),
                "entries_today": events.filter(
                    event_type__in=["ENTRY_FILLED", "PAPER_ENTRY_FILLED"]
                ).count(),
                "exits_today": events.filter(
                    event_type__in=["EXIT_FILLED", "PAPER_EXIT_FILLED", "MANUAL_CLOSE"]
                ).count(),
                "open_positions": positions.count(),
                "closed_trades_today": trades.count(),
                "realized_pnl": _dec(realized),
                "unrealized_pnl": (
                    _dec(sum(unrealized, Decimal("0"))) if unrealized else None
                ),
                "provenance": "paper_simulated",
                "freshness": (
                    "FRESH" if age is not None and age <= 15
                    else "DELAYED" if age is not None and age <= 60
                    else "STALE" if age is not None
                    else "UNKNOWN"
                ),
                "last_event_at": latest.timestamp_utc.isoformat() if latest else None,
            }
        )


class EventListView(BaseView):
    def get(self, request):
        qs = _scoped(IndexPaperEvent.objects.all(), request.user)
        if request.query_params.get("event_type"):
            qs = qs.filter(event_type=request.query_params["event_type"])
        if request.query_params.get("symbol"):
            qs = qs.filter(symbol=request.query_params["symbol"].upper())
        if request.query_params.get("date"):
            try:
                qs = qs.filter(trading_date=date.fromisoformat(request.query_params["date"]))
            except ValueError:
                raise ValidationError({"date": "expected YYYY-MM-DD"})
        try:
            limit = min(200, max(1, int(request.query_params.get("limit", 100))))
        except ValueError:
            raise ValidationError({"limit": "must be an integer"})
        return Response({"results": [_event(r) for r in qs[:limit]]})


class OrderListView(BaseView):
    def get(self, request):
        qs = _scoped(IndexPaperOrder.objects.all(), request.user)
        if request.query_params.get("symbol"):
            qs = qs.filter(symbol=request.query_params["symbol"].upper())
        return Response({"results": [_order(r) for r in qs[:200]]})


class PositionListView(BaseView):
    def get(self, request):
        qs = _scoped(IndexPaperPosition.objects.all(), request.user)
        if request.query_params.get("include_closed") != "1":
            qs = qs.exclude(status__in=["CLOSED", "EXITED"])
        return Response({"results": [_position(r) for r in qs[:200]]})


class TradeListView(BaseView):
    def get(self, request):
        return Response(
            {
                "results": [
                    _trade(r)
                    for r in _scoped(IndexPaperTrade.objects.all(), request.user)[:200]
                ]
            }
        )


class HealthView(BaseView):
    def get(self, request):
        states = _scoped(IndexPaperIngestionState.objects.all(), request.user)
        heartbeat = (
            _scoped(IndexPaperEvent.objects.filter(event_type="HEARTBEAT"), request.user)
            .order_by("-timestamp_utc")
            .first()
        )
        age = (
            int((timezone.now() - heartbeat.timestamp_utc).total_seconds())
            if heartbeat
            else None
        )
        return Response(
            {
                "heartbeat": _event(heartbeat) if heartbeat else None,
                "heartbeat_age_seconds": age,
                "heartbeat_freshness": (
                    "FRESH" if age is not None and age <= 15
                    else "DELAYED" if age is not None and age <= 60
                    else "STALE" if age is not None
                    else "UNKNOWN"
                ),
                "ingestion": [
                    {
                        "file_name": s.file_name,
                        "offset": s.offset,
                        "file_size": s.file_size,
                        "events_processed": s.events_processed,
                        "events_quarantined": s.events_quarantined,
                        "last_success_at": s.last_success_at.isoformat() if s.last_success_at else None,
                        "last_error": s.last_error,
                        "health": s.health,
                    }
                    for s in states
                ],
                "server_time": timezone.now().isoformat(),
            }
        )


class IngestView(BaseView):
    """Manual/timer ingestion trigger; no paper trading action is performed."""

    required_permissions = ["integration.manage"]

    def post(self, request):
        try:
            result = ingest_spool()
        except FileNotFoundError as exc:
            return Response({"error": str(exc)}, status=503)
        except IndexPaperOwnerMissing as exc:
            return Response({"error": str(exc)}, status=409)
        return Response(result)


def _runtime_payload(state):
    return {
        "name": state.name,
        "status": state.status,
        "pid": state.pid,
        "last_started_at": state.last_started_at.isoformat() if state.last_started_at else None,
        "last_stopped_at": state.last_stopped_at.isoformat() if state.last_stopped_at else None,
        "last_heartbeat_at": state.last_heartbeat_at.isoformat() if state.last_heartbeat_at else None,
        "last_error": state.last_error,
        "recovery_state": state.recovery_state,
        "metadata": state.metadata,
    }


class RuntimeBaseView(BaseView):
    required_permissions = ["paper.operate"]

    def runtime_state(self, request):
        state = runtime.status()
        if (
            state.owner_id
            and not _is_platform_admin(request.user)
            and state.owner_id != request.user.pk
        ):
            return None
        return state


class RuntimeStatusView(RuntimeBaseView):
    def get(self, request):
        state = self.runtime_state(request)
        if state is None:
            return Response({"error": "not authorized for this runtime"}, status=403)
        return Response(_runtime_payload(state))


class RuntimeStartView(RuntimeBaseView):
    def post(self, request):
        if request.data.get("confirm") != "START INDEX-AVG PAPER":
            return Response({"error": "typed confirmation required"}, status=400)
        if self.runtime_state(request) is None:
            return Response({"error": "not authorized for this runtime"}, status=403)
        try:
            state = runtime.start(actor=request.user)
        except runtime.RuntimeBlocked as exc:
            record(
                event="index_paper.runtime.start_blocked",
                actor=request.user,
                resource_type="index_paper_runtime",
                resource_id="index-avg-paper",
                outcome="FAILED",
                reason=str(exc),
            )
            return Response({"error": str(exc), "status": "BLOCKED"}, status=503)
        return Response(_runtime_payload(state))


class RuntimeStopView(RuntimeBaseView):
    def post(self, request):
        if request.data.get("confirm") != "STOP INDEX-AVG PAPER":
            return Response({"error": "typed confirmation required"}, status=400)
        if self.runtime_state(request) is None:
            return Response({"error": "not authorized for this runtime"}, status=403)
        return Response(_runtime_payload(runtime.stop(actor=request.user)))


class ManualCloseView(BaseView):
    required_permissions = ["paper.operate"]

    def post(self, request, position_id):
        if request.data.get("confirm") != "CLOSE PAPER POSITION":
            return Response({"error": "typed confirmation required"}, status=400)
        position = _scoped(
            IndexPaperPosition.objects.filter(position_id=position_id), request.user
        ).first()
        if position is None:
            return Response({"error": "position not found"}, status=404)
        if position.status in ("CLOSED", "EXITED"):
            return Response({"error": "position is not open"}, status=409)
        if position.provenance != "paper_simulated":
            return Response({"error": "not a paper position"}, status=409)
        try:
            price = float(request.data.get("price"))
        except (TypeError, ValueError):
            raise ValidationError({"price": "numeric price is required"})
        if price <= 0:
            raise ValidationError({"price": "must be positive"})
        reason = str(request.data.get("reason") or "").strip()
        idempotency_key = str(request.data.get("idempotency_key") or "").strip()
        if not reason or not idempotency_key:
            raise ValidationError(
                {"reason": "required", "idempotency_key": "required"}
            )
        existing = IndexPaperManualCloseRequest.objects.filter(
            position_id=position_id, idempotency_key=idempotency_key
        ).first()
        if existing is not None:
            return Response(
                {
                    "request_id": str(existing.id),
                    "status": existing.status,
                    "executed": existing.status
                    == IndexPaperManualCloseRequest.Status.COMPLETED,
                    "idempotent": True,
                },
                status=200,
            )
        close_request = IndexPaperManualCloseRequest.objects.create(
            owner=position.owner or request.user,
            position_id=position_id,
            price=price,
            reason=reason,
            operator=request.user,
            idempotency_key=idempotency_key,
            status=IndexPaperManualCloseRequest.Status.PENDING_RUNTIME,
        )
        record(
            event="index_paper.manual_close.requested",
            actor=request.user,
            resource_type="index_paper_position",
            resource_id=position_id,
            metadata={
                "request_id": str(close_request.id),
                "price": price,
                "reason": reason,
            },
        )
        queued = runtime.enqueue_manual_close(close_request)
        if not queued:
            record(
                event="index_paper.manual_close.blocked_runner_unavailable",
                actor=request.user,
                resource_type="index_paper_position",
                resource_id=position_id,
                outcome="FAILED",
                reason="runner is not running",
                metadata={"request_id": str(close_request.id)},
            )
        return Response(
            {
                "request_id": str(close_request.id),
                "status": close_request.status,
                "executed": False,
                "queued": queued,
                "note": (
                    "Request is queued for the running PAPER runner."
                    if queued
                    else "Runner is unavailable; request is retained and not executed."
                ),
            },
            status=status.HTTP_202_ACCEPTED,
        )
