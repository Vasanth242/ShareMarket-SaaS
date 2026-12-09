"""Market-data read APIs (synthetic fixture data only in Phase 8)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .contracts import IST_TZ, Candle, Instrument, Quote, Timeframe
from .errors import InstrumentNotFoundError, MarketDataError
from .normalization import ensure_aware, validate_range
from .registry import get_default_provider, get_marketdata_registry


def _d(value: Decimal | None) -> str | None:
    return str(value) if value is not None else None


def serialize_instrument(inst: Instrument) -> dict:
    return {
        "instrument_id": inst.instrument_id,
        "exchange": inst.exchange,
        "trading_symbol": inst.trading_symbol,
        "name": inst.name,
        "instrument_type": inst.instrument_type.value,
        "tick_size": _d(inst.tick_size),
        "lot_size": inst.lot_size,
        "expiry": inst.expiry.isoformat() if inst.expiry else None,
        "strike": _d(inst.strike),
        "option_type": inst.option_type.value if inst.option_type else None,
        "isin": inst.isin,
        "is_synthetic": True,
        "source": "fixture",
    }


def serialize_candle(c: Candle) -> dict:
    return {
        "instrument_id": c.instrument_id,
        "timeframe": c.timeframe.value,
        "timestamp": c.timestamp.astimezone(ZoneInfo(IST_TZ)).isoformat(),
        "open": _d(c.open),
        "high": _d(c.high),
        "low": _d(c.low),
        "close": _d(c.close),
        "volume": _d(c.volume),
        "is_synthetic": True,
        "source": "fixture",
    }


def serialize_quote(q: Quote) -> dict:
    return {
        "instrument_id": q.instrument_id,
        "timestamp": q.timestamp.isoformat(),
        "last_price": _d(q.last_price),
        "open": _d(q.open),
        "high": _d(q.high),
        "low": _d(q.low),
        "close": _d(q.close),
        "volume": _d(q.volume),
        "best_bid": _d(q.best_bid),
        "best_ask": _d(q.best_ask),
        "is_synthetic": q.is_synthetic,
        "source": q.source,
    }


def _parse_dt(value: str | None, field: str) -> datetime:
    if not value:
        raise ValidationError({field: "This query parameter is required."})
    parsed = parse_datetime(value)
    if parsed is None:
        # Accept a plain date (midnight IST).
        try:
            from datetime import date as _date

            parsed = datetime.combine(_date.fromisoformat(value), datetime.min.time())
        except ValueError as exc:
            raise ValidationError({field: "Invalid ISO datetime."}) from exc
    return ensure_aware(parsed)


class MarketDataHealthView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        providers = get_marketdata_registry().all()
        return Response(
            {
                "providers": [p.health() for p in providers],
                "synthetic_only": True,
                "note": "All market data in Phase 8 is synthetic fixture data.",
            }
        )


class InstrumentListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        provider = get_default_provider()
        exchange = request.query_params.get("exchange")
        instruments = provider.list_instruments(exchange=exchange)
        return Response([serialize_instrument(i) for i in instruments])


class InstrumentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, instrument_id, *args, **kwargs):
        try:
            instrument = get_default_provider().get_instrument(instrument_id)
        except InstrumentNotFoundError as exc:
            raise NotFound("Instrument not found.") from exc
        except MarketDataError as exc:
            raise ValidationError(str(exc)) from exc
        return Response(serialize_instrument(instrument))


class CandleListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        instrument_id = request.query_params.get("instrument_id")
        if not instrument_id:
            raise ValidationError({"instrument_id": "Required."})
        timeframe_raw = request.query_params.get("timeframe", "5minute")
        start = _parse_dt(
            request.query_params.get("start") or request.query_params.get("from"),
            "start",
        )
        end = _parse_dt(
            request.query_params.get("end") or request.query_params.get("to"),
            "end",
        )
        try:
            validate_range(start, end)
            timeframe = Timeframe.parse(timeframe_raw)
            candles = get_default_provider().get_candles(
                instrument_id, timeframe, start, end
            )
        except InstrumentNotFoundError as exc:
            raise NotFound("Instrument not found.") from exc
        except MarketDataError as exc:
            raise ValidationError(str(exc)) from exc
        return Response([serialize_candle(c) for c in candles])


class QuoteView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, instrument_id, *args, **kwargs):
        try:
            quote = get_default_provider().get_quote(instrument_id)
        except InstrumentNotFoundError as exc:
            raise NotFound("Instrument not found.") from exc
        except MarketDataError as exc:
            raise ValidationError(str(exc)) from exc
        return Response(serialize_quote(quote))
