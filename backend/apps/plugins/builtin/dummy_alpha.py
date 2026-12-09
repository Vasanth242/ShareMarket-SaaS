"""Dummy momentum-style plugin (demonstration only; performs no trading)."""
from __future__ import annotations

from ..contract import PluginHealth, PluginMetadata, StrategyPlugin
from ..versioning import PLUGIN_CONTRACT_VERSION

_SCHEMA = {
    "type": "object",
    "properties": {
        "symbol": {
            "type": "string",
            "minLength": 1,
            "maxLength": 20,
            "description": "Demo instrument label (no market access).",
        },
        "lookback": {
            "type": "integer",
            "minimum": 1,
            "maximum": 200,
            "default": 20,
            "description": "Demo lookback window.",
        },
        "enabled": {"type": "boolean", "default": True},
        "mode": {
            "type": "string",
            "enum": ["PAPER"],
            "default": "PAPER",
            "description": "Only paper mode is permitted in this phase.",
        },
    },
    "required": ["symbol"],
    "additionalProperties": False,
}

_METADATA = PluginMetadata(
    plugin_id="demo-momentum",
    name="Demo Momentum (dummy)",
    description="Harmless demonstration plugin. Does not access brokers, markets or orders.",
    plugin_version="1.0.0",
    strategy_version="1.0.0",
    provider="Platform Demo",
    strategy_slug="demo-momentum",
    contract_version=PLUGIN_CONTRACT_VERSION,
    config_schema=_SCHEMA,
    default_config={
        "symbol": "DEMO",
        "lookback": 20,
        "enabled": True,
        "mode": "PAPER",
    },
    capabilities=("initialize", "configure", "start", "stop", "health", "cleanup"),
    required_interfaces=("config", "logger", "clock"),
    optional_capabilities=("entitlements",),
)


class DummyMomentumPlugin(StrategyPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return _METADATA

    def health(self) -> PluginHealth:
        return PluginHealth.ok("dummy momentum healthy (no trading)")
