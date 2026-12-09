"""Strategy catalogue API: catalogue identity joined with plugin availability."""
from __future__ import annotations

from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.plugins.registry import get_registry
from apps.plugins.versioning import is_contract_compatible

from .models import Strategy


def _strategy_dict(strategy: Strategy) -> dict:
    record = get_registry().find_by_strategy_slug(strategy.slug)
    plugin = None
    if record is not None:
        meta = record.metadata
        plugin = {
            "plugin_id": meta.plugin_id,
            "plugin_version": meta.plugin_version,
            "contract_version": meta.contract_version,
            "contract_compatible": is_contract_compatible(meta.contract_version),
            "state": record.state.value,
        }
    return {
        "slug": strategy.slug,
        "name": strategy.name,
        "description": strategy.description,
        "is_available": strategy.is_available,
        "plugin": plugin,
    }


class StrategyCatalogueListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        return Response([_strategy_dict(s) for s in Strategy.objects.all()])


class StrategyCatalogueDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug, *args, **kwargs):
        strategy = Strategy.objects.filter(slug=slug).first()
        if strategy is None:
            raise NotFound("Strategy not found.")
        return Response(_strategy_dict(strategy))
