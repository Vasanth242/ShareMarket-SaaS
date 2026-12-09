"""Dummy mean-reversion-style plugin (demonstration only; performs no trading)."""
from __future__ import annotations

from ..contract import PluginHealth, PluginMetadata, StrategyPlugin
from ..versioning import PLUGIN_CONTRACT_VERSION

_SCHEMA = {
    "type": "object",
    "properties": {
        "label": {
            "type": "string",
            "minLength": 1,
            "maxLength": 50,
            "description": "Demo label.",
        },
        "threshold": {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
            "default": 0.5,
            "description": "Demo threshold (dimensionless).",
        },
        "risk_percent": {
            "type": "number",
            "minimum": 0.1,
            "maximum": 5,
            "default": 1.0,
            "description": "Demo risk percentage.",
        },
    },
    "required": ["label"],
    "additionalProperties": False,
}

_METADATA = PluginMetadata(
    plugin_id="demo-mean-reversion",
    name="Demo Mean Reversion (dummy)",
    description="Harmless demonstration plugin. Does not access brokers, markets or orders.",
    plugin_version="1.2.0",
    strategy_version="2.0.0",
    provider="Platform Demo",
    strategy_slug="demo-mean-reversion",
    contract_version=PLUGIN_CONTRACT_VERSION,
    config_schema=_SCHEMA,
    default_config={"label": "DEMO-INDEX", "threshold": 0.5, "risk_percent": 1.0},
    capabilities=("initialize", "configure", "start", "stop", "health", "cleanup"),
    required_interfaces=("config", "logger", "clock"),
    optional_capabilities=("entitlements",),
)


class DummyMeanReversionPlugin(StrategyPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return _METADATA

    def health(self) -> PluginHealth:
        return PluginHealth.ok("dummy mean-reversion healthy (no trading)")
