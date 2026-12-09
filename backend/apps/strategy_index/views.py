"""Paper-only Index-avg tick replay API (no scheduler, no broker, no live data)."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.instances import services as instance_services
from apps.marketdata.contracts import StreamEvent
from apps.marketdata.normalization import ensure_aware
from apps.marketdata.ticks import validate_tick_event
from apps.permissions.ownership import get_owned_object_or_404
from apps.plugins.runtime import StrategyRuntimeError, get_runtime

from .plugin import PLUGIN_ID


def _decimal(value, field: str) -> Decimal:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({field: "Invalid decimal."}) from exc
    if not dec.is_finite():
        raise ValidationError({field: "Invalid decimal."})
    return dec


def _parse_timestamp(value, field: str):
    if not value:
        raise ValidationError({field: "This field is required."})
    parsed = parse_datetime(str(value))
    if parsed is None:
        raise ValidationError({field: "Invalid ISO datetime."})
    return ensure_aware(parsed)


def _parse_events(raw) -> list[StreamEvent]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValidationError({"events": "Tick events must be a list."})
    events: list[StreamEvent] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValidationError({"events": f"Event {index} must be an object."})
        instrument_id = item.get("instrument_id")
        if not instrument_id:
            raise ValidationError(
                {"events": f"Event {index}: instrument_id is required."}
            )
        timestamp = _parse_timestamp(
            item.get("timestamp"), f"events[{index}].timestamp"
        )
        last_price = _decimal(
            item.get("last_price"), f"events[{index}].last_price"
        )
        best_bid = (
            _decimal(item["best_bid"], f"events[{index}].best_bid")
            if item.get("best_bid") is not None
            else None
        )
        best_ask = (
            _decimal(item["best_ask"], f"events[{index}].best_ask")
            if item.get("best_ask") is not None
            else None
        )
        volume = (
            _decimal(item["volume"], f"events[{index}].volume")
            if item.get("volume") is not None
            else None
        )
        sequence = item.get("sequence")
        if sequence is not None:
            try:
                sequence = int(sequence)
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    {"events": f"Event {index}: sequence must be an integer."}
                ) from exc
        event = StreamEvent(
            instrument_id=str(instrument_id),
            timestamp=timestamp,
            last_price=last_price,
            volume=volume,
            is_synthetic=True,
            best_bid=best_bid,
            best_ask=best_ask,
            sequence=sequence,
            source="replay",
        )
        errors = validate_tick_event(event)
        if errors:
            raise ValidationError({"events": f"Event {index}: " + "; ".join(errors)})
        events.append(event)
    return events


class IndexReplayView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        from apps.instances.models import StrategyInstance

        instance = get_owned_object_or_404(
            StrategyInstance, request.user, owner_field="user", pk=pk
        )
        if instance.plugin_id != PLUGIN_ID:
            raise ValidationError("This is not an Index-avg instance.")
        if instance.execution_mode != StrategyInstance.ExecutionMode.PAPER:
            raise ValidationError("Live execution is not available.")

        data = request.data if isinstance(request.data, dict) else {}
        events = _parse_events(data.get("events"))
        max_events = int(instance.config.get("max_events_per_batch", 500))
        if len(events) > max_events:
            raise ValidationError(
                {"events": f"At most {max_events} events are allowed per replay."}
            )
        clock = (
            _parse_timestamp(data.get("at"), "at") if data.get("at") else None
        )
        flush = data.get("flush", True)
        if not isinstance(flush, bool):
            raise ValidationError({"flush": "Must be a boolean."})
        if not events and clock is None:
            raise ValidationError(
                {"events": "Provide tick events or an 'at' clock time."}
            )

        try:
            result = get_runtime(instance.plugin_id).run(
                instance,
                {
                    "action": "replay",
                    "events": events,
                    "clock": clock,
                    "flush": flush,
                },
            )
        except StrategyRuntimeError as exc:
            raise ValidationError(str(exc)) from exc

        state = result["state"]
        position = state.get("active_position")
        return Response(
            {
                "instance_id": str(instance.pk),
                "clock": state.get("last_clock"),
                "health": result["health"],
                "actions": result["actions"],
                "trade_date": state.get("trade_date"),
                "prepared": state.get("prepared", False),
                "prepare_error": state.get("prepare_error", ""),
                "strike": state.get("strike"),
                "expiry": state.get("expiry"),
                "reference": state.get("reference"),
                "contracts": state.get("contracts", {}),
                "attempts": state.get("attempts", {}),
                "t1_hit_today": state.get("t1_hit_today", False),
                "simultaneous_skip": state.get("simultaneous_skip", False),
                "position": position,
                "signal_buffer": len(state.get("signal_buffer", [])),
                "last_event_ts": state.get("last_event_ts", ""),
            }
        )


class IndexSnapshotView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        from apps.instances.models import StrategyInstance

        instance = get_owned_object_or_404(
            StrategyInstance, request.user, owner_field="user", pk=pk
        )
        entry = instance_services.get_state(instance, "index", "engine")
        return Response(
            {
                "instance_id": str(instance.pk),
                "plugin_id": instance.plugin_id,
                "status": instance.status,
                "health": instance.health,
                "health_message": instance.health_message,
                "execution_mode": instance.execution_mode,
                "state_version": entry.version if entry else 0,
                "state": entry.value if entry else {},
            }
        )
