"""User-owned market watchlist API; no broker credentials or order capability."""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .errors import InstrumentNotFoundError, MarketDataError
from .models import MarketWatchlist
from .registry import get_default_provider


class WatchlistView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = MarketWatchlist.objects.filter(user=request.user)
        return Response(
            [
                {
                    "id": str(row.id),
                    "instrument_id": row.instrument_id,
                    "created_at": row.created_at.isoformat(),
                }
                for row in rows
            ]
        )

    def post(self, request):
        instrument_id = str(request.data.get("instrument_id") or "").strip()
        if not instrument_id:
            raise ValidationError({"instrument_id": "required"})
        try:
            get_default_provider().get_instrument(instrument_id)
        except InstrumentNotFoundError as exc:
            raise ValidationError({"instrument_id": "unknown instrument"}) from exc
        except MarketDataError as exc:
            raise ValidationError({"instrument_id": str(exc)}) from exc
        row, created = MarketWatchlist.objects.get_or_create(
            user=request.user, instrument_id=instrument_id
        )
        return Response(
            {
                "id": str(row.id),
                "instrument_id": row.instrument_id,
                "created_at": row.created_at.isoformat(),
                "created": created,
            },
            status=201 if created else 200,
        )


class WatchlistDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        row = get_object_or_404(MarketWatchlist, pk=pk, user=request.user)
        row.delete()
        return Response(status=204)
