"""User notification endpoints (own records only)."""
from __future__ import annotations

from django.db.models import Q
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import NotificationEvent
from .serializers import NotificationEventSerializer


def visible_notifications(user):
    return NotificationEvent.objects.filter(Q(user=user) | Q(user__isnull=True))


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = visible_notifications(request.user)
        strategy = str(request.query_params.get("strategy") or "").strip()
        mode = str(request.query_params.get("mode") or "").strip().upper()
        severity = str(request.query_params.get("severity") or "").strip().upper()
        event_type = str(request.query_params.get("event_type") or "").strip()
        unread = str(request.query_params.get("unread") or "").lower()
        if strategy:
            qs = qs.filter(strategy_slug=strategy)
        if mode:
            qs = qs.filter(trading_mode=mode)
        if severity:
            qs = qs.filter(severity=severity)
        if event_type:
            qs = qs.filter(event_type__startswith=event_type)
        if unread in ("1", "true", "yes"):
            qs = qs.filter(is_read=False)

        total = qs.count()
        unread_count = qs.filter(is_read=False).count()
        paged = request.query_params.get("page") is not None
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
            page_size = min(
                max(int(request.query_params.get("page_size", 25)), 1), 200
            )
            limit = page_size
            offset = (page - 1) * page_size
        except (TypeError, ValueError):
            page, page_size, limit, offset = 1, 25, 25, 0
        if not paged:
            try:
                limit = min(max(int(request.query_params.get("limit", 100)), 1), 200)
                offset = max(int(request.query_params.get("offset", 0)), 0)
            except (TypeError, ValueError):
                limit, offset = 100, 0
        rows = qs[offset : offset + limit]
        serialized = NotificationEventSerializer(rows, many=True).data
        if paged:
            return Response(
                {
                    "results": serialized,
                    "count": total,
                    "unread_count": unread_count,
                    "page": page,
                    "page_size": page_size,
                }
            )
        response = Response(serialized)
        response["X-Total-Count"] = str(total)
        response["X-Unread-Count"] = str(unread_count)
        response["X-Limit"] = str(limit)
        response["X-Offset"] = str(offset)
        return response


class NotificationUnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        return Response(
            {"count": visible_notifications(request.user).filter(is_read=False).count()}
        )


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        event = visible_notifications(request.user).filter(pk=pk).first()
        if event is None:
            raise NotFound("Notification not found.")
        if event.user_id == request.user.pk and not event.is_read:
            event.is_read = True
            event.save(update_fields=["is_read"])
        return Response(NotificationEventSerializer(event).data)
