"""Risk configuration and decision APIs (own data only)."""
from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .daily_loss import daily_loss_status
from .models import RiskConfiguration, RiskDecision
from .serializers import RiskConfigurationSerializer, RiskDecisionSerializer
from .services import get_effective_config


class RiskConfigurationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        cfg = RiskConfiguration.objects.filter(user=request.user).first()
        if cfg is None:
            cfg = get_effective_config(request.user)
        return Response(RiskConfigurationSerializer(cfg).data)

    def patch(self, request, *args, **kwargs):
        cfg, _ = RiskConfiguration.objects.get_or_create(user=request.user)
        serializer = RiskConfigurationSerializer(cfg, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class RiskDecisionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = RiskDecision.objects.filter(user=request.user)
        return Response(RiskDecisionSerializer(qs[:200], many=True).data)


class DailyLossView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        return Response(daily_loss_status(request.user, ensure=False))
