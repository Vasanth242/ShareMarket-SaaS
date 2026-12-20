"""Read-only Index-ST PAPER monitoring APIs."""
from __future__ import annotations

from django.conf import settings
from django.db.models import Q
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.permissions.permissions import HasRequiredPermissions
from apps.permissions.services import user_has_permission

from .models import IndexSTEvent, IndexSTIngestionState


def _admin(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user_has_permission(user, "admin.users.manage"))
    )


def _scoped(qs, user):
    return qs if _admin(user) else qs.filter(Q(owner=user) | Q(owner__isnull=True))


class BaseView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["strategies.view"]


class IndexSTStatusView(BaseView):
    def get(self, request):
        state = IndexSTIngestionState.objects.order_by("file_name").first()
        latest = _scoped(IndexSTEvent.objects.all(), request.user).first()
        return Response(
            {
                "enabled": bool(getattr(settings, "INDEX_ST_ENABLED", True)),
                "strategy": "Index-ST",
                "mode": "PAPER",
                "owner_configured": bool(
                    str(getattr(settings, "INDEX_ST_OWNER_EMAIL", "") or "").strip()
                ),
                "notifications_enabled": bool(
                    getattr(settings, "INDEX_ST_NOTIFICATIONS_ENABLED", False)
                ),
                "spool": str(getattr(settings, "INDEX_ST_TELEMETRY_DIR", "")),
                "ingestion": (
                    {
                        "file_name": state.file_name,
                        "offset": state.offset,
                        "file_size": state.file_size,
                        "events_processed": state.events_processed,
                        "events_quarantined": state.events_quarantined,
                        "health": state.health,
                        "last_success_at": (
                            state.last_success_at.isoformat()
                            if state.last_success_at
                            else None
                        ),
                        "last_error": state.last_error,
                    }
                    if state
                    else None
                ),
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
