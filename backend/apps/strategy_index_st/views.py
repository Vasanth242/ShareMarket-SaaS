"""Read-only Index-ST V3.4 PAPER monitoring APIs."""
from __future__ import annotations

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.permissions.permissions import HasRequiredPermissions
from apps.permissions.services import user_has_permission

from .models import IndexSTEvent, IndexSTIngestionState
from .v34_reader import read_v34_snapshot


def _admin(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user_has_permission(user, "admin.users.manage"))
    )


def _scoped(qs, user):
    return qs if _admin(user) else qs.filter(Q(owner=user) | Q(owner__isnull=True))


def _snapshot(day=None):
    database = getattr(settings, "INDEX_ST_RUNTIME_DB", "")
    return read_v34_snapshot(
        database,
        day=day,
        event_limit=getattr(settings, "INDEX_ST_RUNTIME_READ_LIMIT", 200),
        health_limit=getattr(settings, "INDEX_ST_RUNTIME_HEALTH_LIMIT", 50),
    )


def _ingestion_status():
    v34_state = (
        IndexSTIngestionState.objects.filter(file_name__startswith="v34:")
        .order_by("-updated_at")
        .first()
    )
    state = v34_state or IndexSTIngestionState.objects.order_by("-updated_at").first()
    if state is None:
        return None
    return {
        "source": "v34" if v34_state is not None else "jsonl",
        "file_name": state.file_name,
        "offset": state.offset,
        "file_size": state.file_size,
        "events_processed": state.events_processed,
        "events_quarantined": state.events_quarantined,
        "health": state.health,
        "last_success_at": (
            state.last_success_at.isoformat() if state.last_success_at else None
        ),
        "last_error": state.last_error,
    }


class BaseView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["strategies.view"]


class IndexSTStatusView(BaseView):
    def get(self, request):
        today = timezone.localdate().isoformat()
        snapshot = _snapshot(day=today)
        latest = _scoped(IndexSTEvent.objects.all(), request.user).first()
        health = snapshot.get("feed_health") or {}
        latest_health = health.get("latest")
        performance = snapshot.get("daily_performance") or {}
        database = snapshot.get("database") or {}
        return Response(
            {
                "enabled": bool(getattr(settings, "INDEX_ST_ENABLED", True)),
                "strategy": "Index-ST",
                "version": getattr(settings, "INDEX_ST_RUNTIME_VERSION", "V3.4"),
                "mode": "PAPER",
                "owner_configured": bool(
                    str(getattr(settings, "INDEX_ST_OWNER_EMAIL", "") or "").strip()
                ),
                "notifications_enabled": bool(
                    getattr(settings, "INDEX_ST_NOTIFICATIONS_ENABLED", False)
                ),
                "runtime_database": {
                    "available": bool(database.get("available")),
                    "read_only": True,
                    "wal_mode": database.get("wal_mode"),
                    "error": database.get("error"),
                },
                "runtime_health": (
                    latest_health.get("status")
                    if latest_health
                    else ("UNAVAILABLE" if not database.get("available") else "UNKNOWN")
                ),
                "last_event_time": snapshot.get("last_activity_at"),
                "last_feed_health": latest_health,
                "open_position_count": len(snapshot.get("open_positions") or []),
                "pending_setup_count": len(snapshot.get("pending_setups") or []),
                "today_closed_trades": performance.get("closed_trades", 0),
                "today_estimated_net_pnl": performance.get("estimated_net_pnl", 0.0),
                "spool": str(getattr(settings, "INDEX_ST_TELEMETRY_DIR", "")),
                "ingestion": _ingestion_status(),
                "latest_event": (
                    {
                        "event_id": latest.event_id,
                        "event_type": latest.event_type,
                        "index_name": latest.index_name,
                        "trade_id": latest.trade_id,
                        "timestamp_utc": latest.timestamp_utc.isoformat(),
                        "message": latest.message,
                    }
                    if latest
                    else None
                ),
            }
        )


class IndexSTEventListView(BaseView):
    def get(self, request):
        try:
            limit = min(max(int(request.query_params.get("limit", 100)), 1), 200)
        except (TypeError, ValueError):
            limit = 100
        rows = _scoped(IndexSTEvent.objects.all(), request.user)[:limit]
        return Response(
            [
                {
                    "event_id": row.event_id,
                    "event_type": row.event_type,
                    "index_name": row.index_name,
                    "trade_id": row.trade_id,
                    "timestamp_utc": row.timestamp_utc.isoformat(),
                    "message": row.message,
                    "payload": row.payload,
                }
                for row in rows
            ]
        )


class IndexSTPositionsView(BaseView):
    def get(self, request):
        snapshot = _snapshot()
        return Response(
            {
                "version": "V3.4",
                "mode": "PAPER",
                "state_day": snapshot.get("state_day"),
                "open_positions": snapshot.get("open_positions") or [],
                "pending_setups": snapshot.get("pending_setups") or [],
            }
        )


class IndexSTTradesView(BaseView):
    def get(self, request):
        snapshot = _snapshot()
        return Response(
            {
                "version": "V3.4",
                "mode": "PAPER",
                "trades": snapshot.get("closed_trades") or [],
            }
        )


class IndexSTPerformanceView(BaseView):
    def get(self, request):
        day = str(request.query_params.get("day") or timezone.localdate().isoformat())
        snapshot = _snapshot(day=day)
        return Response(snapshot.get("daily_performance") or {"day": day})
