"""Controlled paper-step API for the ST strategy (no scheduler, no live trading)."""
from __future__ import annotations

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.instances import services as instance_services
from apps.permissions.ownership import get_owned_object_or_404
from apps.plugins.runtime import StrategyRuntimeError, get_runtime

from .plugin import PLUGIN_ID


class StStepView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        from apps.instances.models import StrategyInstance

        instance = get_owned_object_or_404(
            StrategyInstance, request.user, owner_field="user", pk=pk
        )
        if instance.plugin_id != PLUGIN_ID:
            raise ValidationError("This is not an ST strategy instance.")
        raw_at = request.data.get("at") if isinstance(request.data, dict) else None
        at = parse_datetime(raw_at) if raw_at else timezone.now()
        if at is None:
            raise ValidationError({"at": "Invalid ISO datetime."})
        if not timezone.is_aware(at):
            at = timezone.make_aware(at)
        try:
            result = get_runtime(instance.plugin_id).run(
                instance, {"action": "step", "at": at}
            )
        except StrategyRuntimeError as exc:
            raise ValidationError(str(exc)) from exc
        return Response(
            {
                "instance_id": str(instance.pk),
                "at": at.isoformat(),
                "health": result["health"],
                "actions": result["actions"],
                "live_trades": list(result["state"].get("live_trades", {}).keys()),
                "waiting_reclaim": list(result["state"].get("waiting_reclaim", {}).keys()),
                "waiting_breakout": list(result["state"].get("waiting_breakout", {}).keys()),
            }
        )


class StSnapshotView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        from apps.instances.models import StrategyInstance

        instance = get_owned_object_or_404(
            StrategyInstance, request.user, owner_field="user", pk=pk
        )
        entry = instance_services.get_state(instance, "st", "engine")
        return Response(
            {
                "instance_id": str(instance.pk),
                "status": instance.status,
                "health": instance.health,
                "execution_mode": instance.execution_mode,
                "state_version": entry.version if entry else 0,
                "state": entry.value if entry else {},
            }
        )
