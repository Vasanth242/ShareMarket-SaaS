"""Trusted Index-ST PAPER plugin declaration.

Execution lives in the external runtime; this plugin only exposes catalogue,
configuration, health and telemetry integration to Django.
"""
from __future__ import annotations

from django.conf import settings

from apps.plugins.contract import PluginHealth, PluginMetadata, StrategyPlugin
from apps.plugins.versioning import PLUGIN_CONTRACT_VERSION

from .config import CONFIG_SCHEMA, DEFAULT_CONFIG, PLUGIN_ID, STRATEGY_SLUG

METADATA = PluginMetadata(
    plugin_id=PLUGIN_ID,
    name="Index-ST - PAPER Trading",
    description=(
        "Multi-index Supertrend touch-and-bounce PAPER strategy with spot breakout "
        "entry, 2-lot sizing, T1/T2/T3 partial exits and durable telemetry. "
        "Live broker orders are structurally absent."
    ),
    plugin_version="1.0.0",
    strategy_version="1.0.0",
    provider="Index-ST authoritative source (integration adapter)",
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
            return PluginHealth.degraded("Index-ST telemetry is disabled in settings.")
        spool = getattr(settings, "INDEX_ST_TELEMETRY_DIR", "")
        if not spool:
            return PluginHealth.degraded("Index-ST telemetry directory is not configured.")
        return PluginHealth.ok("Index-ST PAPER configured; live orders disabled.")
