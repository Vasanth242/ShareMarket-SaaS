"""Authenticated, read-only ST monitoring APIs."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Tuple

from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.permissions.permissions import HasRequiredPermissions

from .models import STEvent, STExecution, STIngestionState, STPositionSnapshot
from .st_monitor import (
    ORDER_EVENT_TYPES,
    health_payload,
    latest_snapshots,
    overview_payload,
    realized_pnl,
    serialize_event,
    serialize_execution,
    serialize_ingestion_state,
    serialize_snapshot,
)


def _int_param(request, name: str, default: int, maximum: int) -> int:
    try:
        value = int(request.query_params.get(name, default))
    except (TypeError, ValueError):
        raise ValidationError({name: "must be an integer"})
    return max(1, min(value, maximum))


def _paginate(queryset, request) -> Tuple[List, Dict]:
    page = _int_param(request, "page", 1, 100000)
    page_size = _int_param(request, "page_size", 50, 200)
    total = queryset.count()
    start = (page - 1) * page_size
    return list(queryset[start:start + page_size]), {
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size,
    }


def _events(request):
    queryset = STEvent.objects.all()
    event_type = request.query_params.get("event_type")
    if event_type:
        queryset = queryset.filter(event_type=event_type)
    symbol = request.query_params.get("symbol")
    if symbol:
        queryset = queryset.filter(symbol=symbol.upper())
    trading_date = request.query_params.get("date")
    if trading_date:
        try:
            queryset = queryset.filter(trading_date=date.fromisoformat(trading_date))
        except ValueError:
            raise ValidationError({"date": "expected YYYY-MM-DD"})
    since = request.query_params.get("since")
    if since:
        try:
            parsed = datetime.fromisoformat(since.replace("Z", "+00:00"))
        except ValueError:
            raise ValidationError({"since": "expected ISO-8601 timestamp"})
        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed)
        queryset = queryset.filter(timestamp_utc__gte=parsed)
    return queryset


class STMonitorBaseView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]


class STMonitorOverviewView(STMonitorBaseView):
    def get(self, request):
        return Response(overview_payload())


class STMonitorEventListView(STMonitorBaseView):
    def get(self, request):
        items, pagination = _paginate(_events(request), request)
        return Response(
            {
                "results": [serialize_event(item) for item in items],
                "pagination": pagination,
                "server_time": timezone.now().isoformat(),
            }
        )


class STMonitorOrderListView(STMonitorBaseView):
    def get(self, request):
        queryset = _events(request).filter(event_type__in=ORDER_EVENT_TYPES)
        items, pagination = _paginate(queryset, request)
        return Response(
            {
                "results": [serialize_event(item) for item in items],
                "pagination": pagination,
                "provenance_note": (
                    "SUBMITTED is not a fill; only CONFIRMED events are broker-confirmed."
                ),
            }
        )


class STMonitorExecutionListView(STMonitorBaseView):
    def get(self, request):
        queryset = STExecution.objects.all()
        symbol = request.query_params.get("symbol")
        if symbol:
            queryset = queryset.filter(symbol=symbol.upper())
        items, pagination = _paginate(queryset, request)
        return Response(
            {
                "results": [serialize_execution(item) for item in items],
                "pagination": pagination,
            }
        )


class STMonitorPositionListView(STMonitorBaseView):
    def get(self, request):
        include_closed = request.query_params.get("include_closed") == "1"
        positions = latest_snapshots(include_closed=include_closed)
        return Response(
            {
                "results": [serialize_snapshot(item) for item in positions],
                "count": len(positions),
            }
        )


def _trade_rows() -> List[Dict]:
    executions = list(
        STExecution.objects.filter(provenance="broker_confirmed").order_by(
            "position_key", "executed_at"
        )
    )
    grouped = defaultdict(list)
    for execution in executions:
        key = execution.position_key or f"{execution.symbol}:{execution.side}"
        grouped[key].append(execution)

    rows = []
    for key, legs in grouped.items():
        pnl = realized_pnl(legs)
        entries = [
            item for item in legs if item.execution_type == STExecution.ExecutionType.ENTRY
        ]
        exits = [
            item for item in legs if item.execution_type == STExecution.ExecutionType.EXIT
        ]
        first = legs[0]
        last = legs[-1]
        net_qty = sum(
            (item.quantity or Decimal("0"))
            * (Decimal("1") if item.execution_type == STExecution.ExecutionType.ENTRY else Decimal("-1"))
            for item in legs
        )
        rows.append(
            {
                "position_key": key,
                "symbol": first.symbol,
                "side": first.side,
                "status": "CLOSED" if net_qty == 0 else "OPEN",
                "entry_quantity": str(
                    sum((item.quantity or Decimal("0") for item in entries), Decimal("0"))
                ),
                "exit_quantity": str(
                    sum((item.quantity or Decimal("0") for item in exits), Decimal("0"))
                ),
                "remaining_quantity": str(net_qty),
                "entries": [serialize_execution(item) for item in entries],
                "exits": [serialize_execution(item) for item in exits],
                "realized_pnl": str(pnl["total_realized"]),
                "realized_pnl_provenance": "broker_confirmed",
                "opened_at": first.executed_at.isoformat(),
                "closed_at": last.executed_at.isoformat() if net_qty == 0 else None,
                "holding_seconds": int(
                    (last.executed_at - first.executed_at).total_seconds()
                ),
            }
        )
    return sorted(rows, key=lambda item: item["opened_at"], reverse=True)


class STMonitorTradeListView(STMonitorBaseView):
    def get(self, request):
        rows = _trade_rows()
        return Response({"results": rows, "count": len(rows)})


def _analytics() -> Dict:
    executions = list(
        STExecution.objects.filter(provenance="broker_confirmed").order_by(
            "position_key", "executed_at"
        )
    )
    pnl = realized_pnl(executions)

    daily = defaultdict(lambda: Decimal("0"))
    buckets = defaultdict(lambda: {"quantity": Decimal("0"), "cost": Decimal("0")})
    for execution in executions:
        key = execution.position_key or f"{execution.symbol}:{execution.side}"
        bucket = buckets[key]
        quantity = execution.quantity or Decimal("0")
        price = execution.average_price
        if quantity <= 0 or price is None:
            continue
        if execution.execution_type == STExecution.ExecutionType.ENTRY:
            bucket["quantity"] += quantity
            bucket["cost"] += quantity * price
            continue
        if bucket["quantity"] <= 0:
            continue
        close_qty = min(quantity, bucket["quantity"])
        average = bucket["cost"] / bucket["quantity"]
        if execution.side.upper() == "SHORT":
            pnl_value = (average - price) * close_qty
        else:
            pnl_value = (price - average) * close_qty
        daily[execution.executed_at.date().isoformat()] += pnl_value
        bucket["cost"] -= average * close_qty
        bucket["quantity"] -= close_qty

    by_symbol = defaultdict(lambda: {"realized": Decimal("0"), "trades": 0})
    for item in pnl["positions"]:
        symbol = item["position_key"].split(":")[1] if ":" in item["position_key"] else item["position_key"]
        by_symbol[symbol]["realized"] += item["realized"]
        if item["realized"] != 0:
            by_symbol[symbol]["trades"] += 1

    winners = sum(1 for item in pnl["positions"] if item["realized"] > 0)
    losers = sum(1 for item in pnl["positions"] if item["realized"] < 0)
    decided = winners + losers

    return {
        "total_realized_pnl": str(pnl["total_realized"]),
        "provenance": "broker_confirmed",
        "winners": winners,
        "losers": losers,
        "win_rate": round(winners / decided * 100, 2) if decided else None,
        "daily_series": [
            {"date": day, "realized_pnl": str(value)}
            for day, value in sorted(daily.items())
        ],
        "by_symbol": [
            {
                "symbol": symbol,
                "realized_pnl": str(value["realized"]),
                "trades": value["trades"],
            }
            for symbol, value in sorted(by_symbol.items())
        ],
        "position_breakdown": [
            {
                "position_key": item["position_key"],
                "side": item["side"],
                "realized_pnl": str(item["realized"]),
                "open_quantity": str(item["open_quantity"]),
                "unmatched_exit_quantity": str(item["unmatched_exit_quantity"]),
            }
            for item in pnl["positions"]
        ],
    }


class STMonitorAnalyticsView(STMonitorBaseView):
    def get(self, request):
        return Response(_analytics())


class STMonitorHealthView(STMonitorBaseView):
    def get(self, request):
        payload = health_payload()
        payload["server_time"] = timezone.now().isoformat()
        return Response(payload)


class STMonitorIngestionHealthView(STMonitorBaseView):
    def get(self, request):
        states = STIngestionState.objects.order_by("file_name")
        return Response(
            {
                "results": [serialize_ingestion_state(item) for item in states],
                "count": states.count(),
            }
        )
