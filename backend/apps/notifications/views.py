"""User notification endpoints (own records only)."""
from __future__ import annotations

from django.db.models import Q
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import NotificationEvent
from .serializers import NotificationEventSerializer


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = NotificationEvent.objects.filter(
            Q(user=request.user) | Q(user__isnull=True)
        )
        return Response(NotificationEventSerializer(qs[:200], many=True).data)


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        event = NotificationEvent.objects.filter(
            Q(user=request.user) | Q(user__isnull=True), pk=pk
        ).first()
        if event is None:
            raise NotFound("Notification not found.")
        if event.user_id == request.user.pk and not event.is_read:
            event.is_read = True
            event.save(update_fields=["is_read"])
        return Response(NotificationEventSerializer(event).data)
