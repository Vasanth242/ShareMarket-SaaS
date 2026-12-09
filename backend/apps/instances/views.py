"""Strategy-instance APIs (ownership-scoped; paper only)."""
from __future__ import annotations

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Strategy
from apps.permissions.ownership import get_owned_object_or_404

from . import services
from .models import StrategyInstance
from .serializers import (
    StatePutSerializer,
    StrategyInstanceCreateSerializer,
    StrategyInstanceSerializer,
    StrategyInstanceStateSerializer,
    StrategyInstanceUpdateSerializer,
)


def _get_owned(request, pk) -> StrategyInstance:
    return get_owned_object_or_404(
        StrategyInstance, request.user, owner_field="user", pk=pk
    )


def _handle(exc: services.InstanceError):
    raise ValidationError(str(exc))


class StrategyInstanceListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = StrategyInstance.objects.filter(user=request.user).select_related("strategy")
        return Response(StrategyInstanceSerializer(qs, many=True).data)

    def post(self, request, *args, **kwargs):
        serializer = StrategyInstanceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        strategy = Strategy.objects.filter(slug=data["strategy_slug"]).first()
        if strategy is None:
            raise ValidationError({"strategy_slug": "Strategy not found."})
        try:
            instance = services.create_instance(
                user=request.user,
                strategy=strategy,
                name=data["name"],
                config=data.get("config"),
                execution_mode=data.get("execution_mode", "PAPER"),
            )
        except services.InstanceError as exc:
            _handle(exc)
        return Response(StrategyInstanceSerializer(instance).data, status=201)


class StrategyInstanceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        return Response(StrategyInstanceSerializer(_get_owned(request, pk)).data)

    def patch(self, request, pk, *args, **kwargs):
        instance = _get_owned(request, pk)
        serializer = StrategyInstanceUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            if "name" in data:
                instance.name = data["name"][:150]
                instance.save(update_fields=["name", "updated_at"])
            if "config" in data:
                instance = services.configure_instance(instance, data["config"])
        except services.InstanceError as exc:
            _handle(exc)
        return Response(StrategyInstanceSerializer(instance).data)


class StrategyInstanceActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, action, *args, **kwargs):
        instance = _get_owned(request, pk)
        try:
            if action == "start":
                instance = services.start_instance(instance)
            elif action == "stop":
                instance = services.stop_instance(instance)
            elif action == "disable":
                instance = services.disable_instance(instance)
            elif action == "enable":
                instance = services.enable_instance(instance)
            else:
                raise ValidationError("Unknown action.")
        except services.InstanceError as exc:
            _handle(exc)
        return Response(StrategyInstanceSerializer(instance).data)


class StrategyInstanceHealthView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        instance = _get_owned(request, pk)
        return Response(
            {
                "id": str(instance.pk),
                "status": instance.status,
                "health": instance.health,
                "health_message": instance.health_message,
                "execution_mode": instance.execution_mode,
            }
        )


class StrategyInstanceStateListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        instance = _get_owned(request, pk)
        namespace = request.query_params.get("namespace")
        entries = services.list_state(instance, namespace)
        return Response(StrategyInstanceStateSerializer(entries, many=True).data)


class StrategyInstanceStateDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, namespace, key, *args, **kwargs):
        instance = _get_owned(request, pk)
        entry = services.get_state(instance, namespace, key)
        if entry is None:
            raise NotFound("State entry not found.")
        return Response(StrategyInstanceStateSerializer(entry).data)

    def put(self, request, pk, namespace, key, *args, **kwargs):
        instance = _get_owned(request, pk)
        serializer = StatePutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            entry = services.set_state(
                instance,
                namespace,
                key,
                serializer.validated_data["value"],
                serializer.validated_data.get("expected_version"),
            )
        except services.InstanceError as exc:
            _handle(exc)
        return Response(StrategyInstanceStateSerializer(entry).data)
