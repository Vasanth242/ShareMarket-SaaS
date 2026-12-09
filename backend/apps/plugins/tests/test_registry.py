from __future__ import annotations

from django.test import SimpleTestCase

from apps.plugins.context import build_context
from apps.plugins.errors import (
    PluginLifecycleError,
    PluginNotFound,
    PluginRegistrationError,
    PluginStateError,
)
from apps.plugins.registry import PluginRegistry, PluginState
from apps.plugins.tests.factories import DummyPlugin, make_metadata


class RegistryTests(SimpleTestCase):
    def setUp(self):
        self.registry = PluginRegistry()
        self.plugin = DummyPlugin()
        self.pid = self.plugin.metadata.plugin_id

    def _ready(self):
        self.registry.register(self.plugin)
        self.registry.validate(self.pid)
        self.registry.initialize(self.pid, build_context(self.plugin.metadata))
        self.registry.configure(
            self.pid, dict(self.plugin.metadata.default_config)
        )

    def test_register(self):
        record = self.registry.register(self.plugin)
        self.assertEqual(record.state, PluginState.REGISTERED)
        self.assertTrue(self.registry.exists(self.pid))
        self.assertEqual(self.registry.ids(), [self.pid])

    def test_duplicate_registration_rejected(self):
        self.registry.register(self.plugin)
        with self.assertRaises(PluginRegistrationError):
            self.registry.register(DummyPlugin())

    def test_invalid_metadata_registration_rejected(self):
        bad = DummyPlugin(metadata=make_metadata(plugin_version="nope"))
        with self.assertRaises(PluginRegistrationError):
            self.registry.register(bad)

    def test_get_missing_raises(self):
        with self.assertRaises(PluginNotFound):
            self.registry.get("missing")

    def test_find_by_strategy_slug(self):
        self.registry.register(self.plugin)
        found = self.registry.find_by_strategy_slug("test-strategy")
        self.assertIsNotNone(found)
        self.assertIsNone(self.registry.find_by_strategy_slug("nope"))

    def test_full_lifecycle(self):
        self._ready()
        self.assertEqual(self.registry.get(self.pid).state, PluginState.READY)
        self.registry.disable(self.pid)
        self.assertEqual(self.registry.get(self.pid).state, PluginState.DISABLED)
        self.registry.enable(self.pid)
        self.assertEqual(self.registry.get(self.pid).state, PluginState.READY)

    def test_invalid_transition_rejected(self):
        self.registry.register(self.plugin)
        with self.assertRaises(PluginStateError):
            self.registry.configure(self.pid, {"x": 1})

    def test_initialize_failure_sets_error(self):
        plugin = DummyPlugin(fail_initialize=True)
        self.registry.register(plugin)
        self.registry.validate(plugin.metadata.plugin_id)
        with self.assertRaises(PluginLifecycleError):
            self.registry.initialize(
                plugin.metadata.plugin_id, build_context(plugin.metadata)
            )
        self.assertEqual(
            self.registry.get(plugin.metadata.plugin_id).state, PluginState.ERROR
        )

    def test_invalid_config_sets_error(self):
        self.registry.register(self.plugin)
        self.registry.validate(self.pid)
        self.registry.initialize(self.pid, build_context(self.plugin.metadata))
        with self.assertRaises(PluginLifecycleError):
            self.registry.configure(self.pid, {})
        self.assertEqual(self.registry.get(self.pid).state, PluginState.ERROR)

    def test_health_ok_and_fail(self):
        healthy = DummyPlugin()
        self.registry.register(healthy)
        self.assertEqual(self.registry.health(healthy.metadata.plugin_id).status, "OK")

        registry2 = PluginRegistry()
        unhealthy = DummyPlugin(
            metadata=make_metadata(plugin_id="test-unhealthy"),
            fail_health=True,
        )
        registry2.register(unhealthy)
        self.assertEqual(
            registry2.health(unhealthy.metadata.plugin_id).status, "FAIL"
        )

    def test_cleanup_removes_plugin(self):
        self.registry.register(self.plugin)
        self.registry.cleanup(self.pid)
        self.assertFalse(self.registry.exists(self.pid))
        self.assertTrue(self.plugin.cleaned)
