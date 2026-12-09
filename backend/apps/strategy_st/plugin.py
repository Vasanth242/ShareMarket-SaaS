"""Trusted ST Daily Touch plugin (paper-only). Orchestration lives in engine.py."""
from __future__ import annotations

from apps.plugins.contract import PluginHealth, PluginMetadata, StrategyPlugin
from apps.plugins.versioning import PLUGIN_CONTRACT_VERSION

from .config import CONFIG_SCHEMA, DEFAULT_CONFIG

PLUGIN_ID = "st-daily-touch"
STRATEGY_SLUG = "st-daily-touch"

METADATA = PluginMetadata(
    plugin_id=PLUGIN_ID,
    name="ST Daily Touch (Reclaim/Breakout)",
    description=(
        "Intraday F&O-equity reclaim/breakout around a fixed previous-day Supertrend. "
        "Adapted from STdailytouchzerodha; paper-only in this platform phase."
    ),
    plugin_version="1.0.0",
    strategy_version="1.0.0",
    provider="Platform (adapted from STdailytouchzerodha)",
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


class StDailyTouchPlugin(StrategyPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return METADATA

    @property
    def runtime(self):
        from .dispatch import StDailyTouchRuntime

        return StDailyTouchRuntime()

    def health(self) -> PluginHealth:
        return PluginHealth.ok("ST daily-touch configured (paper-only; no live trading)")
