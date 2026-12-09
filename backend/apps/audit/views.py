"""Admin audit-trail read API (read-only; no mutation endpoints)."""
from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.permissions.permissions import HasRequiredPermissions

from .models import AuditRecord
from .serializers import AuditRecordSerializer


class AuditListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.audit.view"]

    def get(self, request, *args, **kwargs):
        qs = AuditRecord.objects.all()
        event = request.query_params.get("event")
        if event:
            qs = qs.filter(event__startswith=event)
        resource_type = request.query_params.get("resource_type")
        if resource_type:
            qs = qs.filter(resource_type=resource_type)
        user_id = request.query_params.get("user_id")
        if user_id:
            qs = qs.filter(user_id=user_id)
        try:
            limit = min(max(int(request.query_params.get("limit", 200)), 1), 500)
        except ValueError:
            limit = 200
        return Response(AuditRecordSerializer(qs[:limit], many=True).data)
