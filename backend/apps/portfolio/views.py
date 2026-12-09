"""Read-only paper portfolio API (own data only; no broker/live data)."""
from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .reconciliation import reconcile_user
from .services import build_portfolio


class PaperPortfolioView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        return Response(build_portfolio(request.user))


class ReconciliationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        return Response(reconcile_user(request.user))
