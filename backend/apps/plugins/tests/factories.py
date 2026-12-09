"""Test helpers: configurable dummy plugins and metadata builders."""
from __future__ import annotations

from apps.plugins.contract import PluginHealth, PluginMetadata, StrategyPlugin
from apps.plugins.versioning import PLUGIN_CONTRACT_VERSION


def make_metadata(**overrides) -> PluginMetadata:
    base = dict(
        plugin_id="test-plugin",
        name="Test Plugin",
        description="Test",
        plugin_version="1.0.0",
        strategy_version="1.0.0",
        provider="Tests",
        strategy_slug="test-strategy",
        contract_version=PLUGIN_CONTRACT_VERSION,
        config_schema={
            "type": "object",
            "properties": {"x": {"type": "integer", "minimum": 1}},
            "required": ["x"],
            "additionalProperties": False,
        },
        default_config={"x": 1},
        capabilities=("initialize", "configure", "health", "cleanup"),
        required_interfaces=("config", "logger", "clock"),
    )
    base.update(overrides)
    return PluginMetadata(**base)


class DummyPlugin(StrategyPlugin):
    def __init__(self, metadata: PluginMetadata | None = None, **kwargs):
        super().__init__()
        self._metadata = metadata or make_metadata()
        self.fail_initialize = kwargs.get("fail_initialize", False)
        self.fail_health = kwargs.get("fail_health", False)
        self.cleaned = False

    @property
    def metadata(self) -> PluginMetadata:
        return self._metadata

    def initialize(self, context):
        if self.fail_initialize:
            raise RuntimeError("initialization boom")
        super().initialize(context)

    def health(self) -> PluginHealth:
        if self.fail_health:
            return PluginHealth.fail("unhealthy")
        return PluginHealth.ok("ok")

    def cleanup(self) -> None:
        self.cleaned = True
        super().cleanup()
