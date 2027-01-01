"""Trusted Index-ST PAPER plugin declaration.

Execution lives in the external runtime; this plugin only exposes catalogue,
configuration, health and telemetry integration to Django.
"""
from __future__ import annotations

from pathlib import Path

from django.conf import settings

from apps.plugins.contract import PluginHealth, PluginMetadata, StrategyPlugin
from apps.plugins.versioning import PLUGIN_CONTRACT_VERSION

from .config import (
    CONFIG_SCHEMA,
    DEFAULT_CONFIG,
    PLUGIN_ID,
    RUNTIME_VERSION,
    STRATEGY_SLUG,
)

METADATA = PluginMetadata(
    plugin_id=PLUGIN_ID,
    name="Index-ST V3.4 - PAPER Trading",
    description=(
        "Index-ST V3.4 M11 multi-index Supertrend PAPER strategy with "
        "spot-breakout entries and three-lot staged exits. The strategy runs "
        "as an independent paper application; ShareMarket monitors its journal "
        "read-only. Live broker orders are structurally absent."
    ),
    plugin_version="1.1.0",
    strategy_version="3.4.0",
    provider=f"Index-ST {RUNTIME_VERSION} authoritative source (monitoring adapter)",
    strategy_slug=STRATEGY_SLUG,
    contract_version=PLUGIN_CONTRACT_VERSION,
    config_schema=CONFIG_SCHEMA,
    default_config=DEFAULT_CONFIG,
    capabilities=("health",),
    required_interfaces=(),
)


class IndexSTPaperPlugin(StrategyPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return METADATA

    def health(self) -> PluginHealth:
        if not getattr(settings, "INDEX_ST_ENABLED", True):
            return PluginHealth.degraded("Index-ST is disabled in settings.")
        database = getattr(settings, "INDEX_ST_RUNTIME_DB", "")
        if not database:
            return PluginHealth.degraded("Index-ST V3.4 runtime database is not configured.")
        if not Path(database).is_file():
            return PluginHealth.degraded(
                "Index-ST V3.4 runtime database is not available; monitoring is degraded."
            )
        return PluginHealth.ok(
            "Index-ST V3.4 PAPER configured; live orders disabled."
        )
