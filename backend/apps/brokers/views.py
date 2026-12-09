"""Broker adapter & connection APIs. No credentials are ever returned."""
from __future__ import annotations

from dataclasses import asdict

from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.permissions.ownership import get_owned_object_or_404

from . import services
from .errors import (
    BrokerAdapterNotFoundError,
    BrokerCredentialError,
    BrokerError,
    BrokerInvalidRequestError,
)
from .models import BrokerConnection
from .registry import get_broker_registry
from .serializers import (
    BrokerConnectionCreateSerializer,
    BrokerConnectionSerializer,
    BrokerConnectionUpdateSerializer,
)


def _serialize_adapter(adapter) -> dict:
    meta = adapter.metadata
    caps = meta.capability_summary()
    return {
        "broker_id": meta.broker_id,
        "name": meta.name,
        "description": meta.description,
        "adapter_version": meta.adapter_version,
        "broker_version": meta.broker_version,
        "is_simulated": meta.is_simulated,
        "is_operational": meta.is_operational,
        "real_validation_implemented": meta.is_operational,
        "capabilities": caps,
        "market_data_enabled": caps["market_data_enabled"],
        "orders_enabled": caps["orders_enabled"],
        "credential_fields": meta.credential_fields,
    }


def _handle(exc: BrokerError):
    if isinstance(
        exc,
        (BrokerCredentialError, BrokerInvalidRequestError, BrokerAdapterNotFoundError),
    ):
        raise ValidationError(str(exc))
    # Unsupported/config/other: safe server-side error.
    raise APIException(detail=str(exc))


class BrokerAdapterListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        return Response([_serialize_adapter(a) for a in get_broker_registry().all()])


class BrokerAdapterDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, broker_id, *args, **kwargs):
        try:
            adapter = get_broker_registry().get(broker_id)
        except BrokerAdapterNotFoundError as exc:
            raise NotFound("Broker adapter not found.") from exc
        return Response(_serialize_adapter(adapter))


class BrokerConnectionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = BrokerConnection.objects.filter(user=request.user)
        return Response(BrokerConnectionSerializer(qs, many=True).data)

    def post(self, request, *args, **kwargs):
        serializer = BrokerConnectionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            connection = services.create_connection(
                user=request.user,
                broker_id=data["broker_id"],
                display_name=data.get("display_name", ""),
                credentials=data["credentials"],
                metadata=data.get("metadata") or {},
            )
        except BrokerError as exc:
            _handle(exc)
        return Response(
            BrokerConnectionSerializer(connection).data,
            status=status.HTTP_201_CREATED,
        )


class BrokerConnectionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _get(self, request, pk):
        return get_owned_object_or_404(
            BrokerConnection, request.user, owner_field="user", pk=pk
        )

    def get(self, request, pk, *args, **kwargs):
        return Response(BrokerConnectionSerializer(self._get(request, pk)).data)

    def patch(self, request, pk, *args, **kwargs):
        connection = self._get(request, pk)
        serializer = BrokerConnectionUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            connection = services.update_connection(
                connection,
                display_name=data.get("display_name"),
                credentials=data.get("credentials"),
                metadata=data.get("metadata"),
            )
        except BrokerError as exc:
            _handle(exc)
        return Response(BrokerConnectionSerializer(connection).data)

    def delete(self, request, pk, *args, **kwargs):
        connection = self._get(request, pk)
        services.delete_connection(connection)
        return Response(status=status.HTTP_204_NO_CONTENT)


class BrokerConnectionValidateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        connection = get_owned_object_or_404(
            BrokerConnection, request.user, owner_field="user", pk=pk
        )
        try:
            outcome = services.validate_connection(connection)
        except BrokerError as exc:
            _handle(exc)
        return Response(
            {
                "connection": BrokerConnectionSerializer(connection).data,
                "validation": asdict(outcome),
            }
        )


class BrokerConnectionDisconnectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        connection = get_owned_object_or_404(
            BrokerConnection, request.user, owner_field="user", pk=pk
        )
        try:
            connection = services.disconnect_connection(connection)
        except BrokerError as exc:
            _handle(exc)
        return Response(BrokerConnectionSerializer(connection).data)


class BrokerConnectionDisableView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        connection = get_owned_object_or_404(
            BrokerConnection, request.user, owner_field="user", pk=pk
        )
        try:
            connection = services.disable_connection(connection)
        except BrokerError as exc:
            _handle(exc)
        return Response(BrokerConnectionSerializer(connection).data)


class BrokerConnectionEnableView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        connection = get_owned_object_or_404(
            BrokerConnection, request.user, owner_field="user", pk=pk
        )
        try:
            connection = services.enable_connection(connection)
        except BrokerError as exc:
            _handle(exc)
        return Response(BrokerConnectionSerializer(connection).data)
