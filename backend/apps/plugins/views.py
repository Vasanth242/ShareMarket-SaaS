"""Plugin metadata / status / schema / validation APIs (read + validate only)."""
from __future__ import annotations

from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .errors import PluginNotFound
from .registry import PluginRecord, get_registry
from .serializers import ConfigValidationSerializer
from .versioning import PLUGIN_CONTRACT_VERSION, is_contract_compatible


def _plugin_dict(record: PluginRecord, *, include_health: bool = False) -> dict:
    meta = record.metadata
    data = {
        "plugin_id": meta.plugin_id,
        "name": meta.name,
        "description": meta.description,
        "provider": meta.provider,
        "strategy_slug": meta.strategy_slug,
        "plugin_version": meta.plugin_version,
        "strategy_version": meta.strategy_version,
        "contract_version": meta.contract_version,
        "platform_contract_version": PLUGIN_CONTRACT_VERSION,
        "contract_compatible": is_contract_compatible(meta.contract_version),
        "state": record.state.value,
        "capabilities": list(meta.capabilities),
        "required_interfaces": list(meta.required_interfaces),
        "optional_capabilities": list(meta.optional_capabilities),
    }
    if include_health:
        health = get_registry().health(meta.plugin_id)
        data["health"] = {"status": health.status, "message": health.message}
    return data


def _get_record(plugin_id: str) -> PluginRecord:
    try:
        return get_registry().get(plugin_id)
    except PluginNotFound as exc:
        raise NotFound("Plugin not found.") from exc


class PluginListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        return Response([_plugin_dict(r) for r in get_registry().all()])


class PluginDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, plugin_id, *args, **kwargs):
        record = _get_record(plugin_id)
        return Response(_plugin_dict(record, include_health=True))


class PluginSchemaView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, plugin_id, *args, **kwargs):
        record = _get_record(plugin_id)
        schema = dict(record.metadata.config_schema)
        return Response(
            {
                "plugin_id": record.metadata.plugin_id,
                "config_schema": schema,
                "required": list(schema.get("required", [])),
            }
        )


class PluginValidateConfigView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, plugin_id, *args, **kwargs):
        record = _get_record(plugin_id)
        serializer = ConfigValidationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        errors = record.plugin.validate_config(serializer.validated_data["config"])
        return Response({"valid": not errors, "errors": errors})


class PluginHealthView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, plugin_id, *args, **kwargs):
        record = _get_record(plugin_id)
        health = get_registry().health(plugin_id)
        return Response(
            {
                "plugin_id": plugin_id,
                "state": record.state.value,
                "health": {"status": health.status, "message": health.message},
            }
        )
