"""Trusted SaaS plugin declaration for the original Supertrend Index-avg PAPER engine."""
from __future__ import annotations

from apps.plugins.contract import PluginHealth, PluginMetadata, StrategyPlugin
from apps.plugins.versioning import PLUGIN_CONTRACT_VERSION

PLUGIN_ID = "index-avg-paper"
STRATEGY_SLUG = "index-avg-paper"

METADATA = PluginMetadata(
    plugin_id=PLUGIN_ID,
    name="Index-avg — PAPER Trading",
    description=(
        "Original multi-index Supertrend PAPER engine from the external Index-avg "
        "source. Decisions are preserved; execution is simulated and isolated from "
        "live broker order APIs."
    ),
    plugin_version="1.0.0",
    strategy_version="1.0.0",
    provider="Index-avg original source (integration adapter)",
    strategy_slug=STRATEGY_SLUG,
    contract_version=PLUGIN_CONTRACT_VERSION,
    config_schema={"type": "object", "properties": {}, "additionalProperties": False},
    default_config={},
    capabilities=("health",),
    required_interfaces=(),
)


class IndexAvgPaperPlugin(StrategyPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return METADATA

    def health(self) -> PluginHealth:
        return PluginHealth.degraded(
            "Original Index-avg runner adapter is installed locally; feed/operational validation pending."
        )
