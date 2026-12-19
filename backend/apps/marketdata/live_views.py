"""Read-only latest market-data state for authenticated website users."""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


class LiveMarketDataView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        path = Path(getattr(settings, "MARKETDATA_STATE_FILE", ""))
        if not path.is_file():
            return Response(
                {"available": False, "reason": "Market-data bridge has not published state."},
                status=503,
            )
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return Response(
                {"available": False, "reason": "Market-data state is unreadable."},
                status=503,
            )
        payload["available"] = True
        return Response(payload)
