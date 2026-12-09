"""Order-intent and paper-order APIs (ownership-scoped; paper only)."""
from __future__ import annotations

from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.instances.models import StrategyInstance
from apps.permissions.ownership import get_owned_object_or_404

from . import services
from .models import OrderIntent, PaperOrder
from .serializers import (
    ExecuteIntentSerializer,
    OrderIntentCreateSerializer,
    OrderIntentSerializer,
    PaperOrderSerializer,
)


def _handle(exc: services.ExecutionError):
    raise ValidationError({"code": exc.code, "detail": str(exc)})


class OrderIntentListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = OrderIntent.objects.filter(user=request.user)
        return Response(OrderIntentSerializer(qs[:200], many=True).data)

    def post(self, request, *args, **kwargs):
        serializer = OrderIntentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        instance = None
        if data.get("instance"):
            instance = get_owned_object_or_404(
                StrategyInstance, request.user, owner_field="user", pk=data["instance"]
            )

        try:
            intent = services.create_intent(
                user=request.user,
                instance=instance,
                strategy_slug=data.get("strategy_slug", ""),
                instrument_id=data["instrument_id"],
                side=data["side"],
                quantity=data["quantity"],
                order_type=data["order_type"],
                intent_type=data["intent_type"],
                price=data.get("price"),
                trigger_price=data.get("trigger_price"),
                execution_mode=data.get("execution_mode", "PAPER"),
                idempotency_key=data["idempotency_key"],
            )
        except services.ExecutionError as exc:
            _handle(exc)
        return Response(OrderIntentSerializer(intent).data, status=201)


class OrderIntentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        intent = get_owned_object_or_404(
            OrderIntent, request.user, owner_field="user", pk=pk
        )
        return Response(OrderIntentSerializer(intent).data)


class OrderIntentExecuteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        intent = get_owned_object_or_404(
            OrderIntent, request.user, owner_field="user", pk=pk
        )
        serializer = ExecuteIntentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            order = services.execute_intent(
                intent,
                fill_model=data.get("fill_model", "immediate_full"),
                fill_price=data.get("fill_price"),
                fill_quantity=data.get("fill_quantity"),
            )
        except services.ExecutionError as exc:
            _handle(exc)
        intent.refresh_from_db()
        return Response(
            {
                "intent": OrderIntentSerializer(intent).data,
                "order": PaperOrderSerializer(order).data,
            }
        )


class PaperOrderListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = PaperOrder.objects.filter(user=request.user).select_related(
            "intent", "instance"
        ).prefetch_related("events")
        return Response(PaperOrderSerializer(qs[:200], many=True).data)


class PaperOrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        order = get_owned_object_or_404(
            PaperOrder, request.user, owner_field="user", pk=pk
        )
        return Response(PaperOrderSerializer(order).data)
