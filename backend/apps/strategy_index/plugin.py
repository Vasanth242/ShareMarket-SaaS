"""Trusted Index-avg plugin (paper-only). Orchestration lives in engine.py."""
from __future__ import annotations

from apps.plugins.contract import PluginHealth, PluginMetadata, StrategyPlugin
from apps.plugins.versioning import PLUGIN_CONTRACT_VERSION

from .config import CONFIG_SCHEMA, DEFAULT_CONFIG

PLUGIN_ID = "index-avg"
STRATEGY_SLUG = "index-avg"

METADATA = PluginMetadata(
    plugin_id=PLUGIN_ID,
    name="Index-avg (NIFTY Options)",
    description=(
        "Tick-driven NIFTY 50 option strategy using previous-session strike/reference, "
        "CE/PE opening or cross signals and fixed-point SL/trailing. Adapted from "
        "Index-avg; paper-only in this platform phase."
    ),
    plugin_version="1.0.0",
    strategy_version="1.0.0",
    provider="Platform (adapted from Index-avg)",
    strategy_slug=STRATEGY_SLUG,
    contract_version=PLUGIN_CONTRACT_VERSION,
    config_schema=CONFIG_SCHEMA,
    default_config=DEFAULT_CONFIG,
    capabilities=("initialize", "configure", "start", "stop", "health", "cleanup"),
    required_interfaces=(
        "config",
        "logger",
        "clock",
        "market_data",
        "execution",
        "risk",
        "state",
        "notifications",
    ),
    optional_capabilities=("entitlements",),
)


class IndexAvgPlugin(StrategyPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return METADATA

    @property
    def runtime(self):
        from .runtime import IndexAvgRuntime

        return IndexAvgRuntime()

    def health(self) -> PluginHealth:
        return PluginHealth.ok("Index-avg configured (paper-only; no live trading)")
